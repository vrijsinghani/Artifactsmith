"""MCP API (port 8780, bearer auth) + a separate cookieless preview origin (port 8781)."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from collections.abc import Callable
from typing import Annotated, Any

import uvicorn
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from . import __version__, stdio_mode
from .asset_http import preview_asset, shared_asset, upload_asset
from .assets import ASSET_BYTES_RE
from .config import CFG, _setting
from .fonts import FONT_HEADERS, font_bytes, inject_fonts
from .llm import openai_key_missing
from .markdown_view import MarkdownViewError, is_markdown_primary, markdown_share_html
from .oauth_grants import resolve_bearer
from .oauth_origin import authenticate_header
from .renderers import MIME, SOURCE_NAME
from .service import ALL_PERMS, AMError, Service, page_title, stamp_share_title, unsign
from .share_credit import stamp_share_credit
from .store import is_storage_outage
from .web.routes import build_pages
from .web.trial_pages import _CARD_PATH

SVC: Service | None = None

INSTRUCTIONS = (
    "Artifact service. Want a styled page? Pass Markdown to publish and it is styled automatically "
    "(omit format when you pass markdown and no html; style defaults to house and is applied when the "
    "page is opened). You can still pass format=markdown. Or call create with source_content. Raw HTML "
    "in publish is only for a page you designed yourself: it is shown exactly as given, with no "
    "ArtifactSmith styling. Pass format for pdf, docx, or xlsx. "
    "create and edit queue a background build and return artifact_id, version, and job_id immediately. "
    "publish skips the model and runs the same safety checks. An optional note is stored and shown by inspect. "
    "include_content on inspect reads that version's text back. Call status with wait (up to 90 seconds) "
    "until the job is done, failed, or needs_input, then show the card (title, version, preview_url, "
    "assumptions). Pass the user's exact words in verbatim_request. Pass your notes as "
    "source_content or source_files. If a needed fact is missing, the job ends as needs_input with a short "
    "missing message and stores no file. create and publish do not publish a share link. "
    "prepare_asset_upload returns a signed PUT URL for one video or poster on an HTML artifact "
    "(permission edit; hosted tokens cannot call it). share publishes a "
    "public link for one exact version (lifetime AM_SHARE_TTL_DAYS; 0 means until revoked). unshare revokes "
    "immediately. A token reaches only its own workspace and only the permissions it was granted."
)


def _transport_security() -> TransportSecuritySettings:
    hosts = list(CFG.allowed_hosts)
    origins = list(CFG.allowed_origins)
    enabled = bool(hosts or origins)
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=enabled,
        allowed_hosts=hosts,
        allowed_origins=origins,
    )


mcp = FastMCP(
    "artifacts",
    instructions=INSTRUCTIONS,
    stateless_http=True,
    json_response=True,
    streamable_http_path="/mcp",
    transport_security=_transport_security(),
)


_list_tools = mcp.list_tools


_HIDDEN_FROM_HOSTED = frozenset({"publish", "prepare_asset_upload"})


async def _list_tools_for_caller() -> list[Any]:
    """Hosted trial and demo tokens do not see publish or prepare_asset_upload."""
    tools = await _list_tools()
    try:
        request = mcp._mcp_server.request_context.request
    except LookupError:
        return tools
    principal = getattr(request, "scope", {}).get("am_principal") if request is not None else None
    if isinstance(principal, dict) and (principal.get("trial") or principal.get("demo")):
        return [tool for tool in tools if tool.name not in _HIDDEN_FROM_HOSTED]
    return tools


mcp.list_tools = _list_tools_for_caller  # type: ignore[method-assign]
mcp._mcp_server.list_tools()(_list_tools_for_caller)  # type: ignore[no-untyped-call]


def _ann(title: str, *, read_only: bool, destructive: bool, open_world: bool) -> ToolAnnotations:
    """OpenAI Apps hints. Each flag is an explicit boolean, not the SDK default."""
    return ToolAnnotations(
        title=title,
        readOnlyHint=read_only,
        destructiveHint=destructive,
        openWorldHint=open_world,
    )


def _svc() -> Service:
    if SVC is None:
        raise AMError("server is not ready")
    return SVC


def _local_owner() -> dict[str, Any]:
    return {
        "id": "local",
        "name": "local",
        "workspace": "local",
        "perms": set(ALL_PERMS),
        "trial": False,
    }


def _principal(ctx: Context[Any, Any, Any]) -> dict[str, Any]:
    try:
        req = ctx.request_context.request
    except LookupError:
        raise AMError("unauthenticated") from None
    if req is not None:
        principal = req.scope.get("am_principal")
        if not isinstance(principal, dict):
            raise AMError("unauthenticated")
        return principal
    if stdio_mode.enabled:
        return _local_owner()
    raise AMError("unauthenticated")


def _stdio_blocks_inspect(principal: dict[str, Any], artifact_id: str, version: int | None) -> bool:
    """A done inspect reads manifest.json even when content is left off."""
    if not stdio_mode.enabled:
        return False
    try:
        artifact = _svc().get_artifact(principal, artifact_id)
    except AMError:
        return False
    rows = _svc().db.all(
        "SELECT version, status FROM versions WHERE artifact_id=? ORDER BY version",
        artifact["id"],
    )
    if version is None:
        target = next((row for row in reversed(rows) if row["status"] == "done"), None)
    else:
        target = next((row for row in rows if int(row["version"]) == int(version)), None)
    return target is not None and target["status"] == "done"


def _stdio_status_reads_manifest(principal: dict[str, Any], artifact_id: str | None, job_id: str | None) -> bool:
    """status reads the manifest only for a done published version."""
    if not stdio_mode.enabled:
        return False
    from .builder import PUBLISHED_MODEL

    svc = _svc()
    try:
        if job_id:
            job = svc.db.one("SELECT * FROM jobs WHERE id=?", job_id)
            if not job:
                return False
            artifact = svc.get_artifact(principal, str(job["artifact_id"]))
            version = job["version"]
        else:
            if not artifact_id:
                return False
            artifact = svc.get_artifact(principal, artifact_id)
            version = svc.db.must("SELECT MAX(version) m FROM versions WHERE artifact_id=?", artifact["id"])["m"]
    except AMError:
        return False
    if version is None:
        return False
    row = svc.db.one(
        "SELECT status, model FROM versions WHERE artifact_id=? AND version=?",
        artifact["id"],
        version,
    )
    return row is not None and row["status"] == "done" and row.get("model") == PUBLISHED_MODEL


_PAGE_UNAVAILABLE = "This page is briefly unavailable. Try again in a minute."
_TOOL_UNAVAILABLE = "Object storage is briefly unavailable. Try again in a minute."


def _storage_down(exc: BaseException) -> bool:
    if not is_storage_outage(exc):
        return False
    logging.getLogger("artifactsmith").warning("object storage unavailable: %s", type(exc).__name__)
    return True


def _unavailable_page() -> PlainTextResponse:
    return PlainTextResponse(
        _PAGE_UNAVAILABLE,
        status_code=503,
        headers={"Cache-Control": "no-store", "Retry-After": "5"},
    )


def _tool_outage(exc: BaseException) -> dict[str, str] | None:
    if not _storage_down(exc):
        return None
    return {"error": _TOOL_UNAVAILABLE}


def _run(fn: Callable[..., dict[str, Any]], *a: Any, **k: Any) -> dict[str, Any]:
    try:
        return fn(*a, **k)
    except AMError as e:
        return {"error": str(e)}
    except Exception as exc:
        failed = _tool_outage(exc)
        if failed is not None:
            return failed
        raise


@mcp.tool(
    title="Create artifact",
    annotations=_ann("Create artifact", read_only=False, destructive=False, open_world=False),
)
def create(
    ctx: Context[Any, Any, Any],
    verbatim_request: str,
    display_name: Annotated[
        str | None,
        Field(
            description=(
                "Human title shown on cards and in the catalog. Optional if slug is set "
                "(then it defaults to the slug). At most 200 characters. "
                'Example: "Pilot store brief". Provide display_name or slug (at least one).'
            )
        ),
    ] = None,
    slug: Annotated[
        str | None,
        Field(
            description=(
                "URL key unique in the workspace. Optional if display_name is set "
                "(then derived from the title: lowercase, accents folded, other characters become hyphens). "
                "2-63 characters of a-z, 0-9, and hyphen; must start with a letter or digit. "
                'Example: "pilot-store-brief". Provide display_name or slug (at least one).'
            )
        ),
    ] = None,
    kind: str = "web_static",
    source_content: str | None = None,
    source_files: list[dict[str, str]] | None = None,
    format: str | None = None,
    style: str | None = None,
    mode: Annotated[
        str | None,
        Field(
            description=(
                "Build mode for a first HTML page: fast or full. "
                "fast writes Markdown and the server renders the style. "
                "full is the HTML build. Default is AM_BUILD_MODE (full), "
                "or fast when the style is listed in AM_FAST_STYLES. "
                "A complete HTML source, or a request to publish that HTML as-is, stays full when mode is omitted. "
                "Mentioning HTML next to unchanged does not. "
                "Other formats ignore fast."
            )
        ),
    ] = None,
    workspace: str | None = None,
    model: str | None = None,
    capabilities: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Queue a new artifact. Returns artifact_id, version, and job_id immediately.
    Then call status(job_id, wait=90).

    Want a styled page from text you already wrote? Publish that Markdown. It is styled automatically
    when format is omitted and no html is passed (format=markdown; style defaults to house).
    Want the server to write the page? Pass source_content here.
    Raw HTML in publish is shown exactly as given, with no ArtifactSmith styling.

    Required: verbatim_request (the user's exact words; the whole scope).

    display_name is the human title on cards (optional if slug is set; defaults to the slug;
    at most 200 characters; example "Pilot store brief"). slug is the workspace URL key
    (optional if display_name is set; otherwise derived from the title; 2-63 chars of a-z, 0-9,
    and hyphen, starting with a letter or digit; example "pilot-store-brief"). Provide at least one.
    kind defaults to web_static (the only kind in this release).

    format is html (default), markdown, pdf, docx, or xlsx. The model writes content. A fixed renderer
    writes the bytes. html uses the visual style (house, bold, editorial, playful, terminal, swiss;
    default AM_DEFAULT_STYLE, usually house). On markdown, pdf, docx, and xlsx the model prompt does
    not use that visual style. A markdown page is still shown in the recorded style when it is opened.

    mode is fast or full (default AM_BUILD_MODE, usually full). When mode is omitted and the
    style is listed in AM_FAST_STYLES, the default is fast instead. fast applies to a first HTML
    build: the model writes Markdown and the server renders it. full is the HTML build.
    Other formats ignore fast. An explicit mode still wins. A complete HTML source, or a request
    to publish that HTML as-is, stays full when mode is omitted. Mentioning HTML beside "unchanged" does not.

    Pass your notes as source_content. source_content (optional, up to 200 KB total with
    source_files) is those notes: the facts the page is built from. The builder uses only
    verbatim_request plus source_content and source_files for facts.

    source_files (optional) is a list of {name, content} objects under the same 200 KB cap.

    If a needed fact is missing from those notes, the job ends as needs_input with a short missing
    message and stores no file. Call create again with the same slug after you pass the notes as
    source_content.

    create does not create a share link. When checks fail, the server retries the model once, so a
    failed build takes about twice as long to report as a clean one."""
    stdio_mode.refuse()
    return _run(
        _svc().create,
        _principal(ctx),
        slug=slug,
        display_name=display_name,
        kind=kind,
        verbatim_request=verbatim_request,
        format=format,
        workspace=workspace,
        model=model,
        source_content=source_content,
        source_files=source_files,
        capabilities=capabilities,
        idempotency_key=idempotency_key,
        style=style,
        mode=mode,
    )


@mcp.tool(
    title="Edit artifact",
    annotations=_ann("Edit artifact", read_only=False, destructive=False, open_world=False),
)
def edit(
    ctx: Context[Any, Any, Any],
    artifact_id: str,
    base_version: int,
    verbatim_request: str,
    source_content: str | None = None,
    source_files: list[dict[str, str]] | None = None,
    workspace: str | None = None,
    model: str | None = None,
    style: str | None = None,
    idempotency_key: str | None = None,
    format: str | None = None,
    display_name: str | None = None,
) -> dict[str, Any]:
    """Build a new version from base_version (the latest done version) using the user's exact change request.
    Returns a conflict if base_version is stale. Inspect, then edit from the latest.

    source_content and source_files (optional, 200 KB total) replace the base version's source.
    If omitted, the base version's source is reused.

    style (optional) is house, bold, editorial, playful, terminal, or swiss. Omit it to keep the
    style the artifact was last built with. It applies to HTML only; other formats accept it and
    ignore it.

    format (optional) is html, markdown, pdf, docx, or xlsx. Omit it to keep the artifact's current
    format. A different format builds this version in that format. When the version is done, the
    artifact's format updates. The artifact id and slug stay the same. Older versions keep the format
    they were built with.

    display_name (optional) is the card title. When this version finishes, that name replaces the
    artifact's display_name. Omit it and a changed page title (the HTML title, or the first Markdown
    heading) becomes the card title instead. The slug stays the same.

    Ends as needs_input with a missing message if the change needs facts that were not supplied."""
    stdio_mode.refuse()
    return _run(
        _svc().edit,
        _principal(ctx),
        artifact_id=artifact_id,
        base_version=base_version,
        verbatim_request=verbatim_request,
        source_content=source_content,
        source_files=source_files,
        workspace=workspace,
        model=model,
        idempotency_key=idempotency_key,
        style=style,
        format=format,
        display_name=display_name,
    )


@mcp.tool(
    title="Publish page",
    annotations=_ann("Publish page", read_only=False, destructive=False, open_world=False),
)
def publish(
    ctx: Context[Any, Any, Any],
    html: str | None = None,
    markdown: str | None = None,
    display_name: str | None = None,
    slug: str | None = None,
    artifact_id: str | None = None,
    base_version: int | None = None,
    format: str | None = None,
    summary: str | None = None,
    assumptions: list[str] | None = None,
    workspace: str | None = None,
    style: str | None = None,
    idempotency_key: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """Store a page you have already finished. Use this when you already have the finished page.
    No model call. Returns artifact_id, version, and job_id immediately. Then call status(job_id, wait=90).
    When the job is done, status and inspect list safety_changes for each safety edit that changed the page.
    HTML publish does not turn bare URLs into links. The document title is stored as given and escaped in the page.
    note is optional. Inspect shows a non-empty note beside "Published a finished page." It is not the
    text a later edit sends to the model. A secret, private link, or over-long note is rejected before a row exists.

    Want a styled page? Pass Markdown and it is styled automatically. Omit format when you pass
    markdown and no html. style is house, bold, editorial, playful, terminal, or swiss (default house)
    and is applied when the page is opened. The stored file stays Markdown. You can still pass
    format=markdown. Diagrams: ```mermaid flowchart/graph and sequenceDiagram are drawn as pictures; other Mermaid types show as code. ```flow and ```sequence also work. On a new artifact, if you also pass html, html is the page unless you set format.
    Raw HTML is shown
    exactly as given, with no ArtifactSmith styling. If that HTML has little or no CSS, the result
    includes warning. Pass format for pdf, docx, or xlsx.

    html is the complete HTML document when format is html. markdown is the finished Markdown when
    format is markdown, pdf, docx, or xlsx. You may pass the other field as well: it is checked for
    secrets and private links and is not rendered. PDF, DOCX, and XLSX do not use the HTML style sheet.

    New artifact: pass display_name or slug (same rules as create). New version of an existing artifact:
    pass artifact_id and base_version (the latest done version). Omit format on an html or markdown
    artifact and markdown with no html is markdown; html with no markdown is html; both fields keep
    the artifact's format. A pdf, docx, or xlsx artifact keeps that format when format is omitted and
    the new page is markdown. Pass format to choose html, markdown, pdf, docx, or xlsx. Pass display_name
    to rename the card when this version finishes. Omit display_name and a changed page title (the HTML
    title, or the first Markdown heading) becomes the card title. The artifact id and slug stay the same.
    Older versions keep the format they were published with.

    The page runs the same safety pipeline as model output: size caps, secret scan, private-link checks,
    the sanitizer, the renderer for format (including PDF, DOCX, and XLSX), and the final sweep. A rejected
    page ends as failed, and error names the check that failed. publish does not create a share link.
    It counts toward the per-token build quota and requires the publish permission.

    summary and assumptions are optional card fields. On a new version, omit summary to keep the
    summary of the latest done version; pass an empty summary to clear it. Each is rejected when the call arrives if it is
    longer than the metadata cap (the same 'metadata exceeds N characters' error the job would report).
    They are also scanned like model output. On markdown, style changes the opened page. On HTML, style
    is recorded and the submitted page is not restyled."""
    stdio_mode.refuse()
    return _run(
        _svc().publish,
        _principal(ctx),
        html=html,
        markdown=markdown,
        slug=slug,
        display_name=display_name,
        artifact_id=artifact_id,
        base_version=base_version,
        format=format,
        summary=summary,
        assumptions=assumptions,
        workspace=workspace,
        idempotency_key=idempotency_key,
        style=style,
        note=note,
    )


# Not read-only: a done card inserts a private /p/ link. wait only polls. The insert is additive.
@mcp.tool(
    title="Build status",
    annotations=_ann("Build status", read_only=False, destructive=False, open_world=False),
)
async def status(
    ctx: Context[Any, Any, Any], artifact_id: str | None = None, job_id: str | None = None, wait: int = 0
) -> dict[str, Any]:
    """Build state (queued, building, done, failed, or needs_input). needs_input includes a missing message.
    Also returns progress and the presentation card. wait (0 to 90 seconds) holds the call open until the
    build finishes."""
    if stdio_mode.enabled:
        wait = 0
    try:
        principal = _principal(ctx)
        if _stdio_status_reads_manifest(principal, artifact_id, job_id):
            stdio_mode.refuse()
        return await _svc().status(principal, artifact_id=artifact_id, job_id=job_id, wait=wait)
    except AMError as e:
        return {"error": str(e)}
    except Exception as exc:
        failed = _tool_outage(exc)
        if failed is not None:
            return failed
        raise


@mcp.tool(
    title="List artifacts",
    annotations=_ann("List artifacts", read_only=True, destructive=False, open_world=False),
)
def list_artifacts(
    ctx: Context[Any, Any, Any],
    workspace: str | None = None,
    kind: str | None = None,
    query: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Catalog of artifacts in your workspace, newest first. Optional kind filter and text query on slug or title."""
    return _run(_svc().list, _principal(ctx), workspace=workspace, kind=kind, query=query, limit=limit)


# Not read-only: a done card inserts a private /p/ link. include_content only reads stored text.
@mcp.tool(
    title="Inspect artifact",
    annotations=_ann("Inspect artifact", read_only=False, destructive=False, open_world=False),
)
def inspect(
    ctx: Context[Any, Any, Any],
    artifact_id: str,
    version: int | None = None,
    include_content: bool = False,
) -> dict[str, Any]:
    """Manifest, files, build log, request history, and share state. Defaults to the latest done version.

    include_content is optional and defaults to false. When true, the target done version adds
    content with file, size_bytes, and text when that text is within the publish character cap.
    PDF, DOCX, and XLSX return content.md and set primary_binary; they do not return the binary.
    Over the cap, size_bytes is set and text is omitted. A store failure sets content_error to
    store_read_failed. The call still requires read permission on this workspace.
    """
    principal = _principal(ctx)
    if _stdio_blocks_inspect(principal, artifact_id, version):
        stdio_mode.refuse()
    return _run(_svc().inspect, principal, artifact_id, version, include_content)


@mcp.tool(
    title="Prepare asset upload",
    annotations=_ann("Prepare asset upload", read_only=False, destructive=False, open_world=False),
)
def prepare_asset_upload(
    ctx: Context[Any, Any, Any],
    artifact_id: Annotated[str, Field(description="HTML artifact that will own the file. Required.")],
    content_type: Annotated[
        str,
        Field(description="video/mp4, video/webm, image/png, image/jpeg, or image/webp. Required."),
    ],
    size: Annotated[int, Field(description="Exact file size in bytes. Required.")],
) -> dict[str, Any]:
    """Signed PUT URL for one video or poster image on an HTML artifact.

    Permission: edit. Hosted trial and demo tokens cannot call this.
    Arguments: artifact_id, content_type, size (all required). size is the exact byte length.
    Returns: asset_id, file (ast_<id>.<ext>), kind, content_type, size, upload (method, url, headers,
    expires_in, single_use), curl, and html that names the file with a relative src or poster.
    The url uses the public share origin. PUT that URL once. Then put the html into an HTML page.
    Example: prepare_asset_upload(artifact_id="art_example", content_type="video/mp4", size=1048576)"""
    return _run(_svc().prepare_asset_upload, _principal(ctx), artifact_id, content_type, size)


# Read-only: the 15-minute download URL is an HMAC, not a stored grant. The audit line does not grant access.
@mcp.tool(
    title="Export file",
    annotations=_ann("Export file", read_only=True, destructive=False, open_world=False),
)
def export(
    ctx: Context[Any, Any, Any],
    artifact_id: Annotated[str, Field(description="Artifact to download. Required.")],
    version: Annotated[
        int | None, Field(description="Done version to download. Optional; defaults to the latest done version.")
    ] = None,
) -> dict[str, Any]:
    """Download link for one rendered file (html, md, pdf, docx, or xlsx).

    Permission: export.
    Arguments: artifact_id (required), version (optional; latest done version).
    Returns: download_url (valid 15 minutes), file, version, sha256, self_contained, expires_in.
    Example: export(artifact_id="art_example", version=1)"""
    return _run(_svc().export, _principal(ctx), artifact_id, version)


@mcp.tool(
    title="Share publicly",
    annotations=_ann("Share publicly", read_only=False, destructive=False, open_world=True),
)
def share(
    ctx: Context[Any, Any, Any],
    artifact_id: Annotated[str, Field(description="Artifact to publish. Required.")],
    version: Annotated[
        int | None,
        Field(
            description=(
                "Done version to pin. Optional. Omit it to follow the latest done version. "
                "Passing a version freezes that version on its own link."
            )
        ),
    ] = None,
    ttl_days: Annotated[
        int | None,
        Field(
            description=(
                "Share lifetime in days. Optional. Defaults to AM_SHARE_TTL_DAYS. "
                "Ignored when AM_SHARE_TTL_DAYS is 0 (the link lasts until revoked). "
                "Otherwise capped by AM_SHARE_TTL_MAX_DAYS."
            )
        ),
    ] = None,
    pin: Annotated[
        bool,
        Field(
            description=(
                "Freeze one version. Optional. True with no version pins the latest done version now. "
                "False with no version follows later versions."
            )
        ),
    ] = False,
) -> dict[str, Any]:
    """Publish a public link. Anyone with the link can open it.

    Permission: share.
    Arguments: artifact_id (required), version (optional; passing it pins that version), ttl_days (optional; ignored when AM_SHARE_TTL_DAYS is 0), pin (optional).
    Returns: state, url, version, follows ("latest" or "pinned"), expires_at, lifetime, reused.
    Omit version to keep serving the latest done version on the same URL.
    Example: share(artifact_id="art_example")
    unshare revokes it immediately."""
    return _run(_svc().share, _principal(ctx), artifact_id, version, ttl_days, pin)


@mcp.tool(
    title="Revoke share link",
    annotations=_ann("Revoke share link", read_only=False, destructive=True, open_world=False),
)
def unshare(
    ctx: Context[Any, Any, Any],
    artifact_id: Annotated[str, Field(description="Artifact whose public links should be revoked. Required.")],
    version: Annotated[
        int | None,
        Field(
            description=(
                "Revoke only this version. Optional. Omit it, or pass 0, to revoke every version of the artifact."
            )
        ),
    ] = None,
) -> dict[str, Any]:
    """Revoke public share links. Takes effect immediately; the old URL returns 404.

    Permission: share.
    Arguments: artifact_id (required), version (optional). A version revokes only pinned links for that version. Omit it, or pass 0, to revoke every public link, including the one that follows the latest version.
    Returns: artifact_id, revoked_links (count), and state. state is "shared" when a public link is still live (with url and follows), and "not_shared" only when none is.
    Example: unshare(artifact_id="art_example")"""
    return _run(_svc().unshare, _principal(ctx), artifact_id, version)


@mcp.tool(
    title="Revoke preview links",
    annotations=_ann("Revoke preview links", read_only=False, destructive=True, open_world=False),
)
def revoke_previews(ctx: Context[Any, Any, Any], artifact_id: str, version: int | None = None) -> dict[str, Any]:
    """Expire private /p/ preview links for an artifact (or one version). Token revocation and signing-key
    rotation do not expire these database-backed capabilities; call this explicitly."""
    return _run(_svc().revoke_previews, _principal(ctx), artifact_id, version)


@mcp.tool(
    title="Delete artifact",
    annotations=_ann("Delete artifact", read_only=False, destructive=True, open_world=False),
)
def delete(
    ctx: Context[Any, Any, Any],
    artifact_id: Annotated[str, Field(description="Artifact to purge. Required.")],
    confirm_token: Annotated[
        str | None,
        Field(
            description=(
                "Confirmation from the first delete call. Optional on the first call (returns a token "
                'valid for 10 minutes). Required on the second call to purge. Example: "AbCdEf...".'
            )
        ),
    ] = None,
) -> dict[str, Any]:
    """Two-step purge of an artifact. Warn the user before the second call.

    Permission: delete.
    Arguments: artifact_id (required), confirm_token (optional until the second call).
    Returns: first call is step "confirm" with confirm_token, title, versions, expires_in "10m", and a warning.
    Second call returns deleted true, artifact_id, and purged_object_versions.
    Example: delete(artifact_id="art_example") then delete(artifact_id="art_example", confirm_token="...")"""
    stdio_mode.refuse()
    return _run(_svc().delete, _principal(ctx), artifact_id, confirm_token)


# Paths on the API app that never require a bearer token.
_PUBLIC_API_PATHS = frozenset({"/healthz", "/.well-known/openai-apps-challenge"})


# ---------------- bearer auth + per-token permissions for the API origin ----------------
class BearerAuth:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in _PUBLIC_API_PATHS:
            await self.app(scope, receive, send)
            return
        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        auth = headers.get("authorization", "")
        principal = None
        if auth.lower().startswith("bearer "):
            principal = resolve_bearer(_svc().db, auth[7:].strip())
        if not principal:
            resp = JSONResponse(
                {"error": "unauthorized"}, status_code=401, headers={"WWW-Authenticate": authenticate_header()}
            )
            await resp(scope, receive, send)
            return
        scope.update({"am_principal": principal})
        await self.app(scope, receive, send)
        return


def _public_page(path: str) -> bool:
    """Pages and OAuth discovery. These are not behind the bearer token."""
    if path.startswith("/app") or path.startswith("/trial/") or path.startswith("/.well-known/oauth-"):
        return True
    return path in {
        "/",
        "/try",
        "/try/",
        "/trial",
        "/privacy",
        "/privacy/",
        "/terms",
        "/terms/",
        "/oauth/authorize",
        "/oauth/token",
        "/oauth/register",
        "/oauth/revoke",
        "/oauth/confirm",
        _CARD_PATH,
    }


class ApiApp:
    """MCP bearer API, plus the pages on this same origin.

    /app/, /, /try, /trial/, and the exact card path are not wrapped in BearerAuth.
    The preview origin never mounts them.
    """

    def __init__(self) -> None:
        self.pages = build_pages(_svc)
        self.api = BearerAuth(mcp.streamable_http_app())

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Lifespan has no path. It must reach the MCP app so its session manager starts.
        if scope["type"] == "http":
            path = scope["path"]
            if _public_page(path):
                await self.pages(scope, receive, send)
                return
        await self.api(scope, receive, send)


async def healthz(request: Request) -> JSONResponse:
    return JSONResponse({"ok": True, "service": "artifactsmith", "version": __version__})


def _openai_apps_challenge() -> str:
    """Challenge token with surrounding whitespace removed. Empty means unset."""
    return _setting("AM_OPENAI_APPS_CHALLENGE", "")


async def openai_apps_challenge(_request: Request) -> Response:
    """Plain-text domain check for the OpenAI Apps directory. No auth."""
    token = _openai_apps_challenge()
    if not token:
        return PlainTextResponse("not found", status_code=404, headers={"Cache-Control": "no-store"})
    return PlainTextResponse(token, media_type="text/plain", headers={"Cache-Control": "no-store"})


mcp.custom_route("/healthz", methods=["GET"])(healthz)
mcp.custom_route("/.well-known/openai-apps-challenge", methods=["GET"])(openai_apps_challenge)


# ---------------- preview origin (separate port = separate origin; no cookies, strict CSP) ----------------
CSP = (
    "default-src 'none'; img-src 'self' data:; media-src 'self' data:; style-src 'unsafe-inline'; "
    "script-src 'none'; font-src 'self' data:; connect-src 'none'; form-action 'none'; frame-ancestors 'none'; "
    "base-uri 'none'; sandbox allow-popups allow-popups-to-escape-sandbox allow-top-navigation-by-user-activation"
)


def _trial_chrome(aid: str, data: bytes) -> bytes:
    """noindex and an abuse footer for a trial workspace. Other pages are unchanged."""
    from . import trial as trial_mod

    row = _svc().db.one("SELECT workspace FROM artifacts WHERE id=?", aid)
    if row is None or not trial_mod.workspace_is_trial(_svc().db, str(row["workspace"])):
        return data
    return trial_mod.stamp_trial_chrome(data, trial_mod.abuse_email())


def _serve(data: bytes, ctype: str, fname: str, attachment: bool) -> Response:
    headers = {
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": CSP,
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    if attachment:
        headers["Content-Disposition"] = f'attachment; filename="{fname}"'
    return Response(data, media_type=ctype, headers=headers)


def _not_found() -> PlainTextResponse:
    return PlainTextResponse("not found", status_code=404, headers={"Cache-Control": "no-store"})


def _view_html(aid: str, page: bytes, *, credit: bool) -> bytes:
    """Trial chrome, then house fonts, then the share credit. Downloads skip this."""
    shown = inject_fonts(_trial_chrome(aid, page))
    if credit:
        return stamp_share_credit(shown)
    return shown


def _font_miss() -> Response:
    return Response(status_code=404, headers={"Cache-Control": "no-store"})


async def font_asset_slash(_request: Request) -> Response:
    return _font_miss()


async def font_asset(request: Request) -> Response:
    """One of the three house font files. Any other name is an empty 404."""
    if request.url.query:
        return _font_miss()
    name = str(request.path_params.get("name", ""))
    if "/" in name or name.endswith("/"):
        return _font_miss()
    data = font_bytes(name)
    if data is None:
        return _font_miss()
    return Response(data, media_type="font/woff2", headers=FONT_HEADERS)


def _asset_slash_redirect(request: Request, body: bytes) -> Response | None:
    """A bare /s/<id> or /p/<id> cannot resolve a relative asset name. Send the slash form."""
    path = request.url.path
    if path.endswith("/") or ASSET_BYTES_RE.search(body) is None:
        return None
    return Response(status_code=308, headers={"Location": f"{path}/", "Cache-Control": "no-store"})


def _html_page(request: Request, body: bytes, content_type: str, name: str) -> Response:
    redirect = _asset_slash_redirect(request, body)
    if redirect is not None:
        return redirect
    return _serve(body, content_type, name, attachment=False)


async def _open_page(
    request: Request,
    *,
    aid: str,
    version: int,
    sha: str | None,
    raw: bool,
    attachment: bool,
    credit: bool = False,
) -> Response:
    try:
        data, ct, name, title, style = await asyncio.to_thread(_svc().read_primary_view, aid, version)
    except AMError:
        return _not_found()
    except Exception as exc:
        if _storage_down(exc):
            return _unavailable_page()
        raise
    if sha is not None and hashlib.sha256(data).hexdigest() != sha:
        return _not_found()
    if raw:
        return _serve(data, ct, name, attachment=attachment)
    latest = await asyncio.to_thread(_svc().latest_done_version, aid)
    shown = title if latest == version else (page_title({name: data}, name) or title)
    if is_markdown_primary(name, ct):
        try:
            html = await asyncio.to_thread(markdown_share_html, data, title=shown, style=style)
        except MarkdownViewError:
            logging.getLogger("artifactsmith").warning("markdown view refused artifact=%s version=%s", aid, version)
            return _not_found()
        return _html_page(
            request,
            _view_html(aid, stamp_share_title(html, shown), credit=credit),
            MIME["html"],
            SOURCE_NAME["html"],
        )
    if name.endswith(".html") or (ct or "").lower().startswith("text/html"):
        page = stamp_share_title(data, shown)
        return _html_page(request, _view_html(aid, page, credit=credit), ct, name)
    return _serve(data, ct, name, attachment=False)


async def preview(request: Request) -> Response:
    tok = request.path_params["token"]
    sl = _svc().short_lookup(tok)
    if not sl:
        return PlainTextResponse("link expired or invalid", status_code=404, headers={"Cache-Control": "no-store"})
    download = request.url.path.endswith("/" + SOURCE_NAME["markdown"])
    raw = download or request.query_params.get("raw") == "1"
    return await _open_page(
        request,
        aid=sl["artifact_id"],
        version=int(sl["version"]),
        sha=None,
        raw=raw,
        attachment=download,
    )


async def download(request: Request) -> Response:
    p = unsign(request.path_params["token"])
    if not p or "f" not in p:
        return PlainTextResponse("link expired or invalid", status_code=404, headers={"Cache-Control": "no-store"})
    try:
        data, ct, _ = await asyncio.to_thread(_svc().read_file, p["a"], int(p["v"]), p["f"])
    except AMError:
        return _not_found()
    except Exception as exc:
        if _storage_down(exc):
            return _unavailable_page()
        raise
    return _serve(data, ct, p.get("n") or p["f"], attachment=True)


async def shared(request: Request) -> Response:
    s = _svc().share_lookup(request.path_params["sid"])
    if not s:
        return _not_found()
    target = await asyncio.to_thread(_svc().share_target, s)
    if target is None:
        return _not_found()
    version, sha = target
    download = request.url.path.endswith("/" + SOURCE_NAME["markdown"])
    raw = download or request.query_params.get("raw") == "1"
    return await _open_page(
        request,
        aid=s["artifact_id"],
        version=version,
        sha=sha,
        raw=raw,
        attachment=download,
        credit=True,
    )


preview_app = Starlette(
    routes=[
        Route("/p/{token}", preview),
        Route("/p/{token}/", preview),
        Route("/p/{token}/document.md", preview),
        Route("/p/{token}/{file}", preview_asset, methods=["GET", "HEAD"]),
        Route("/dl/{token}", download),
        Route("/s/_fonts-assets", font_asset_slash, methods=["GET", "HEAD"]),
        Route("/s/_fonts-assets/", font_asset_slash, methods=["GET", "HEAD"]),
        Route("/s/_fonts-assets/{name:path}", font_asset, methods=["GET", "HEAD"]),
        Route("/s/{sid}", shared),
        Route("/s/{sid}/", shared),
        Route("/s/{sid}/document.md", shared),
        Route("/s/{sid}/{file}", shared_asset, methods=["GET", "HEAD"]),
        Route("/u/{token}", upload_asset, methods=["PUT"]),
        Route("/healthz", healthz),
    ]
)


def missing_openai_key_warning(base: str, key: str) -> bool:
    """True when the configured LLM host is api.openai.com and no key is set."""
    return openai_key_missing(base, key)


async def main() -> None:
    global SVC
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    log = logging.getLogger("artifactsmith")
    if missing_openai_key_warning(CFG.normalized_llm_base(), CFG.llm_key()):
        log.warning(
            "OPENAI_API_KEY / AM_LLM_KEY is empty while AM_LLM_BASE points at api.openai.com; "
            "create will fail with HTTP 401 until you set a key or point AM_LLM_BASE at a local gateway"
        )
    svc = Service()
    SVC = svc
    svc.store.ensure_bucket()
    # Bind the loop before accepting connections so early MCP enqueues are thread-safe.
    svc.bind_loop(asyncio.get_running_loop())
    api_app = ApiApp()
    api = uvicorn.Server(
        uvicorn.Config(
            api_app, host=CFG.host, port=CFG.api_port, log_level="info", proxy_headers=False, server_header=False
        )
    )
    prev = uvicorn.Server(
        uvicorn.Config(
            preview_app,
            host=CFG.host,
            port=CFG.preview_port,
            log_level="warning",
            proxy_headers=False,
            server_header=False,
        )
    )

    async def start_after_boot() -> None:
        await asyncio.sleep(0.5)
        svc.start_workers()

    try:
        await asyncio.gather(api.serve(), prev.serve(), start_after_boot())
    finally:
        await svc.shutdown()
        SVC = None


def run() -> None:
    asyncio.run(main())


def run_stdio() -> None:
    """Serve the registered tools on stdin and stdout.

    Does not bind a port, open the bucket, or start workers. The caller sets
    stdio owner mode and any private data directory before this runs.
    """
    global SVC
    svc = Service()
    SVC = svc
    try:
        mcp.run(transport="stdio")
    finally:
        svc.db.close()
        SVC = None


if __name__ == "__main__":
    run()
