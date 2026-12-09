"""PUT /u/<signed> and GET/HEAD of one hosted file on the preview origin."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from collections.abc import AsyncIterator, Iterator
from typing import Any, cast

from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse

from .assets import FILE_RE, detect_media, kind_cap, object_key
from .service import now, unsign, write_audit
from .store import is_storage_outage

log = logging.getLogger("artifactsmith.assets")

_UPLOADS = asyncio.Semaphore(2)
_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)\Z")
_UPLOAD_INVALID = {"error": "upload link expired or invalid"}
_ASSET_CSP = "default-src 'none'; sandbox"


class _Unsatisfiable(Exception):
    """A single range that starts past the end of the file."""


class _TooLarge(Exception):
    """The body grew past the declared size."""


class _Short(Exception):
    """The body ended before the declared size."""


def _deps() -> Any:
    from . import server as server_mod

    return server_mod


def _invalid() -> JSONResponse:
    return JSONResponse(_UPLOAD_INVALID, status_code=404, headers={"Cache-Control": "no-store"})


def _parse_range(header: str | None, total: int, if_range: str | None) -> tuple[int, int] | None:
    """Inclusive byte span. None means send the whole file."""
    if if_range or not header or "," in header:
        return None
    match = _RANGE_RE.fullmatch(header.strip())
    if match is None:
        return None
    start_s, end_s = match.group(1), match.group(2)
    if start_s == "" and end_s == "":
        return None
    if start_s == "":
        count = int(end_s)
        if count <= 0:
            raise _Unsatisfiable
        if count >= total:
            return (0, total - 1)
        return (total - count, total - 1)
    start = int(start_s)
    if start >= total:
        raise _Unsatisfiable
    if end_s == "":
        return (start, total - 1)
    end = int(end_s)
    if end < start:
        raise _Unsatisfiable
    return (start, min(end, total - 1))


def _etag(sha: str) -> str:
    return f'"{sha[:32]}"'


def _none_match(header: str | None, etag: str) -> bool:
    if not header:
        return False
    return any(part.strip() == etag for part in header.split(","))


def _headers(length: int, etag: str, content_range: str | None = None) -> dict[str, str]:
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
        "ETag": etag,
        "Cache-Control": "private, max-age=300",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Cross-Origin-Resource-Policy": "cross-origin",
        "Content-Security-Policy": _ASSET_CSP,
        "Content-Disposition": "inline",
    }
    if content_range:
        headers["Content-Range"] = content_range
    return headers


async def _read_limited(request: Request, size: int) -> bytes:
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > size:
            raise _TooLarge
        data.extend(chunk)
    if len(data) != size:
        raise _Short
    return bytes(data)


def _content_length(request: Request) -> int | None:
    raw = request.headers.get("content-length")
    if raw is None or not raw.strip():
        return None
    try:
        return int(raw)
    except ValueError:
        return None


async def upload_asset(request: Request) -> Response:
    """Store one pending asset. The signed URL is the only credential."""
    payload = unsign(request.path_params["token"])
    asset_id = payload.get("u") if isinstance(payload, dict) else None
    if not isinstance(asset_id, str):
        return _invalid()
    server = _deps()
    row = server._svc().db.one("SELECT * FROM assets WHERE id=?", asset_id)
    if not row:
        return _invalid()
    if row["state"] == "ready":
        return JSONResponse(
            {"error": "upload already completed"}, status_code=409, headers={"Cache-Control": "no-store"}
        )
    if row["state"] != "pending" or float(row["expires_at"]) <= now():
        return _invalid()
    length = _content_length(request)
    if length is None:
        return JSONResponse(
            {"error": "content length required"}, status_code=411, headers={"Cache-Control": "no-store"}
        )
    size = int(row["size"])
    if length != size:
        return JSONResponse({"error": "size mismatch"}, status_code=400, headers={"Cache-Control": "no-store"})
    if length > kind_cap(str(row["kind"])):
        return JSONResponse({"error": "payload too large"}, status_code=413, headers={"Cache-Control": "no-store"})
    declared = str(row["content_type"])
    file_name = f"{row['id']}.{row['ext']}"
    key = object_key(str(row["workspace"]), str(row["artifact_id"]), file_name)
    async with _UPLOADS:
        try:
            data = await _read_limited(request, size)
        except _TooLarge:
            return JSONResponse({"error": "payload too large"}, status_code=413, headers={"Cache-Control": "no-store"})
        except _Short:
            return JSONResponse({"error": "size mismatch"}, status_code=400, headers={"Cache-Control": "no-store"})
        if detect_media(data) != declared:
            return JSONResponse(
                {"error": f"file content does not match {declared}"},
                status_code=415,
                headers={"Cache-Control": "no-store"},
            )
        digest = hashlib.sha256(data).hexdigest()
        try:
            await asyncio.to_thread(server._svc().store.put, key, data, declared)
        except Exception as exc:
            if is_storage_outage(exc):
                log.warning("asset upload storage unavailable: %s", type(exc).__name__)
                return JSONResponse(
                    {"error": "storage briefly unavailable, retry"},
                    status_code=503,
                    headers={"Cache-Control": "no-store"},
                )
            raise
    with server._svc().db.tx() as conn:
        updated = conn.execute(
            "UPDATE assets SET state='ready', sha256=? WHERE id=? AND state='pending'",
            (digest, row["id"]),
        ).rowcount
    if not updated:
        return JSONResponse(
            {"error": "upload already completed"}, status_code=409, headers={"Cache-Control": "no-store"}
        )
    write_audit(
        str(row["created_by"]),
        "asset_upload",
        artifact_id=row["artifact_id"],
        asset_id=row["id"],
        size=size,
        token_name=row["created_by"],
    )
    log.info("asset status=201 range=")
    return JSONResponse(
        {
            "asset_id": row["id"],
            "file": file_name,
            "content_type": declared,
            "size": size,
            "sha256": digest,
            "state": "ready",
        },
        status_code=201,
        headers={"Cache-Control": "no-store"},
    )


def _next_chunk(iterator: Iterator[bytes]) -> bytes | None:
    try:
        return next(iterator)
    except StopIteration:
        return None


async def _open_body(key: str, start: int, end: int) -> AsyncIterator[bytes] | None:
    """Start the object read. None means storage is down. Other errors propagate."""
    server = _deps()

    def _open() -> Iterator[bytes]:
        return cast(Iterator[bytes], server._svc().store.get_range(key, start, end))

    try:
        iterator = await asyncio.to_thread(_open)
        first = await asyncio.to_thread(_next_chunk, iterator)
    except Exception as exc:
        if is_storage_outage(exc):
            log.warning("asset read storage unavailable: %s", type(exc).__name__)
            return None
        raise

    async def chunks() -> AsyncIterator[bytes]:
        if first is not None:
            yield first
        while True:
            chunk = await asyncio.to_thread(_next_chunk, iterator)
            if chunk is None:
                return
            yield chunk

    return chunks()


async def _serve_ready(request: Request, artifact_id: str) -> Response:
    server = _deps()
    match = FILE_RE.fullmatch(request.path_params["file"])
    if match is None:
        return cast(Response, server._not_found())
    asset_id, ext = match.group(1), match.group(2)
    row = server._svc().db.one(
        "SELECT * FROM assets WHERE id=? AND artifact_id=? AND state='ready'",
        asset_id,
        artifact_id,
    )
    if not row or str(row["ext"]) != ext or not row.get("sha256"):
        return cast(Response, server._not_found())
    total = int(row["size"])
    etag = _etag(str(row["sha256"]))
    if _none_match(request.headers.get("if-none-match"), etag):
        log.info("asset status=304 range=%s", request.headers.get("range", ""))
        return Response(status_code=304, headers=_headers(total, etag), media_type=str(row["content_type"]))
    try:
        span = _parse_range(request.headers.get("range"), total, request.headers.get("if-range"))
    except _Unsatisfiable:
        log.info("asset status=416 range=%s", request.headers.get("range", ""))
        return Response(
            status_code=416,
            headers=_headers(0, etag, f"bytes */{total}"),
            media_type=str(row["content_type"]),
        )
    if span is None:
        start, end = 0, total - 1
        status = 200
        content_range = None
    else:
        start, end = span
        status = 206
        content_range = f"bytes {start}-{end}/{total}"
    length = end - start + 1
    headers = _headers(length, etag, content_range)
    log.info("asset status=%s range=%s", status, request.headers.get("range", ""))
    if request.method == "HEAD":
        return Response(status_code=status, headers=headers, media_type=str(row["content_type"]))
    key = object_key(str(row["workspace"]), str(row["artifact_id"]), f"{row['id']}.{row['ext']}")
    body = await _open_body(key, start, end)
    if body is None:
        return cast(Response, server._unavailable_page())
    return StreamingResponse(body, status_code=status, headers=headers, media_type=str(row["content_type"]))


async def shared_asset(request: Request) -> Response:
    server = _deps()
    share = server._svc().share_lookup(request.path_params["sid"])
    if not share:
        return cast(Response, server._not_found())
    try:
        target = await asyncio.to_thread(server._svc().share_target, share)
    except Exception as exc:
        if server._storage_down(exc):
            return cast(Response, server._unavailable_page())
        raise
    if target is None:
        return cast(Response, server._not_found())
    try:
        return await _serve_ready(request, str(share["artifact_id"]))
    except Exception as exc:
        if server._storage_down(exc):
            return cast(Response, server._unavailable_page())
        raise


async def preview_asset(request: Request) -> Response:
    server = _deps()
    link = server._svc().short_lookup(request.path_params["token"])
    if not link:
        return cast(Response, server._not_found())
    try:
        return await _serve_ready(request, str(link["artifact_id"]))
    except Exception as exc:
        if server._storage_down(exc):
            return cast(Response, server._unavailable_page())
        raise
