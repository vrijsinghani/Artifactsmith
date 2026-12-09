"""Hosted video and poster uploads, sanitizer probes, and asset responses."""

from __future__ import annotations

import asyncio
import hashlib
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import pytest
from starlette.testclient import TestClient
from tests.unit.test_server import FakeStore

import artifactsmith.server as server
from artifactsmith.assets import FILE_RE, detect_media
from artifactsmith.builder import publish_page
from artifactsmith.config import CFG
from artifactsmith.db import DB
from artifactsmith.markdown_view import markdown_share_html
from artifactsmith.renderers import get_renderer
from artifactsmith.renderers.html_sanitize import sanitize_html_document
from artifactsmith.service import ALL_PERMS, AMError, Service, sign

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
_SHARE = "https://share.example"
_LEAK = re.compile(r"192\.168\.|(?:^|[^\d])10\.|127\.|localhost|\.ts\.net|\.internal|store\.example|bucket-example")
_SEEN: list[str] = []
_MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00HELLO"
_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 16
_WEBP = b"RIFF" + b"\x18\x00\x00\x00" + b"WEBP" + b"\x00" * 8
_GIF = b"GIF89a" + b"\x00" * 16
_SVG = b"<svg xmlns='http://www.w3.org/2000/svg'></svg>"
_QT = b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00"
_WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 8 + b"webm" + b"\x00" * 16
_MATROSKA = b"\x1a\x45\xdf\xa3" + b"matroska" + b"\x00" * 16
_PAGE = """<!DOCTYPE html><html><head><title>Clip</title></head><body>
<video controls autoplay onplay="alert(1)" poster="ast_abcdefghijkl.jpg" width="390" height="844">
<source src="ast_abcdefghijkl.mp4" type="video/mp4">
<a href="https://example.com/watch">watch</a>
</video>
</body></html>
"""


@pytest.fixture(autouse=True)
def _public_bodies():
    start = len(_SEEN)
    yield
    blob = "\n".join(_SEEN[start:])
    assert _LEAK.search(blob) is None


@pytest.fixture
def svc(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Service:
    monkeypatch.setattr("artifactsmith.service.Store", FakeStore)
    monkeypatch.setattr(CFG, "share_url", _SHARE)
    monkeypatch.setattr(CFG, "preview_url", "https://preview.example")
    monkeypatch.setattr(CFG, "store_endpoint", "https://store.example")
    monkeypatch.setattr(CFG, "store_bucket", "bucket-example")
    service = Service()
    server.SVC = service
    yield service
    server.SVC = None


def _note(response) -> object:
    ctype = response.headers.get("content-type", "")
    if "json" in ctype or ctype.startswith("text/") or response.status_code >= 400:
        _SEEN.append(response.text)
    return response


def _principal(workspace: str = "alpha", perms: set[str] | None = None, **flags: object) -> dict[str, object]:
    body: dict[str, object] = {
        "id": "tok_1",
        "name": "agent",
        "workspace": workspace,
        "perms": set(ALL_PERMS if perms is None else perms),
    }
    body.update(flags)
    return body


def _seed(svc: Service, aid: str = "art_media0001", workspace: str = "alpha", html: bytes | None = None) -> str:
    page = html if html is not None else b"<html><body><p>HARBOR</p></body></html>"
    now = time.time()
    svc.db.exec(
        "INSERT INTO artifacts (id,workspace,slug,display_name,kind,format,created_by,created_at,updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        aid,
        workspace,
        aid,
        "Clip",
        "web_static",
        "html",
        "agent",
        now,
        now,
    )
    svc.db.exec(
        "INSERT INTO versions (artifact_id,version,base_version,verbatim_request,status,job_id,model,"
        "sha256,primary_file,files_json,assumptions_json,summary,size,source_key,created_by,created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        aid,
        1,
        None,
        "show",
        "done",
        "job_" + aid,
        "m",
        hashlib.sha256(page).hexdigest(),
        "index.html",
        '[{"name":"index.html","content_type":"text/html"}]',
        "[]",
        "ok",
        len(page),
        None,
        "agent",
        now,
    )
    svc.store.put(FakeStore.prefix(workspace, aid, 1) + "index.html", page, "text/html")
    return aid


def _client() -> TestClient:
    return TestClient(server.preview_app)


def _put(url: str, data: bytes, content_type: str = "application/octet-stream"):
    path = urlparse(url).path
    response = _client().put(path, content=data, headers={"Content-Type": content_type})
    _note(response)
    return response


def _asset_count(svc: Service) -> int:
    return int(svc.db.must("SELECT COUNT(*) n FROM assets")["n"])


def test_magic_bytes_match_real_fixtures_and_reject_lookalikes() -> None:
    mp4 = (_FIXTURES / "tiny.mp4").read_bytes()
    webm = (_FIXTURES / "tiny.webm").read_bytes()
    poster = (_FIXTURES / "poster.jpg").read_bytes()
    assert detect_media(mp4) == "video/mp4"
    assert detect_media(webm) == "video/webm"
    assert detect_media(poster) == "image/jpeg"
    assert detect_media(_PNG) == "image/png"
    assert detect_media(_WEBP) == "image/webp"
    assert detect_media(_QT) is None
    assert detect_media(_GIF) is None
    assert detect_media(_SVG) is None
    assert detect_media(_MATROSKA) is None
    assert detect_media(b"random-bytes") is None
    for brand in (b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"M4V ", b"dash"):
        assert detect_media(b"\x00\x00\x00\x18ftyp" + brand + b"\x00\x00\x00\x00") == "video/mp4"


def test_caps_keep_the_documented_defaults() -> None:
    assert CFG.asset_video_max_bytes == 33_554_432
    assert CFG.asset_image_max_bytes == 2_097_152
    assert CFG.asset_artifact_max_bytes == 314_572_800
    assert CFG.asset_artifact_max_count == 40


def test_prepare_returns_a_public_upload_url(svc: Service) -> None:
    aid = _seed(svc)
    body = svc.prepare_asset_upload(_principal(), aid, "video/mp4", len(_MP4))
    assert body["upload"]["url"].startswith(_SHARE + "/u/")
    assert body["upload"]["url"].startswith(CFG.share_url)
    assert "preview.example" not in body["upload"]["url"]
    assert body["file"] == body["asset_id"] + ".mp4"
    assert FILE_RE.fullmatch(body["file"])
    assert body["kind"] == "video"
    assert body["upload"]["method"] == "PUT"
    assert body["upload"]["headers"] == {"Content-Type": "video/mp4"}
    assert body["upload"]["expires_in"] == "15m"
    assert body["upload"]["single_use"] is True
    assert body["file"] in body["html"]
    assert "autoplay" not in body["html"]
    assert body["curl"].startswith("curl -sS --fail-with-body")
    assert body["upload"]["url"] in body["curl"]
    _SEEN.append(str(body))


def test_prepare_image_uses_jpg_and_a_poster(svc: Service) -> None:
    aid = _seed(svc)
    body = svc.prepare_asset_upload(_principal(), aid, "image/jpeg", len(_JPEG))
    assert body["file"].endswith(".jpg")
    assert body["kind"] == "image"
    assert f'poster="{body["file"]}"' in body["html"]
    _SEEN.append(str(body))


@pytest.mark.parametrize(
    ("content_type", "size"),
    [("image/svg+xml", 12), ("text/plain", 4), ("video/mp4", 0), ("video/mp4", 33_554_433)],
)
def test_prepare_rejects_type_and_size_before_a_row(svc: Service, content_type: str, size: int) -> None:
    aid = _seed(svc)
    with pytest.raises(AMError):
        svc.prepare_asset_upload(_principal(), aid, content_type, size)
    assert _asset_count(svc) == 0


def test_prepare_rejects_missing_edit_other_workspace_and_hosted_tokens(svc: Service) -> None:
    aid = _seed(svc)
    with pytest.raises(AMError, match="not permitted to edit"):
        svc.prepare_asset_upload(_principal(perms={"read"}), aid, "video/mp4", 4)
    with pytest.raises(AMError, match="different workspace"):
        svc.prepare_asset_upload(_principal(workspace="beta"), aid, "video/mp4", 4)
    with pytest.raises(AMError, match="hosted tokens cannot upload"):
        svc.prepare_asset_upload(_principal(trial=True), aid, "video/mp4", 4)
    with pytest.raises(AMError, match="hosted tokens cannot upload"):
        svc.prepare_asset_upload(_principal(demo=True), aid, "video/mp4", 4)
    assert _asset_count(svc) == 0


def test_prepare_rejects_the_41st_asset_and_a_total_over_the_cap(svc: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    aid = _seed(svc)
    for _ in range(40):
        svc.prepare_asset_upload(_principal(), aid, "image/png", 1)
    with pytest.raises(AMError, match="artifact asset limit"):
        svc.prepare_asset_upload(_principal(), aid, "image/png", 1)
    assert _asset_count(svc) == 40
    monkeypatch.setattr(CFG, "asset_artifact_max_bytes", 100)
    other = _seed(svc, aid="art_media0002")
    svc.prepare_asset_upload(_principal(), other, "video/mp4", 60)
    with pytest.raises(AMError, match="artifact asset limit"):
        svc.prepare_asset_upload(_principal(), other, "video/mp4", 50)
    assert int(svc.db.must("SELECT COUNT(*) n FROM assets WHERE artifact_id=?", other)["n"]) == 1


def test_expired_pending_rows_do_not_count(svc: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    aid = _seed(svc)
    monkeypatch.setattr(CFG, "asset_artifact_max_count", 1)
    svc.db.exec(
        "INSERT INTO assets (id, artifact_id, workspace, kind, content_type, ext, size, sha256, state, "
        "created_by, created_at, expires_at) VALUES (?,?,?,?,?,?,?,NULL,'pending',?,?,?)",
        "ast_abcdefghijkl",
        aid,
        "alpha",
        "video",
        "video/mp4",
        "mp4",
        10,
        "agent",
        time.time() - 100,
        time.time() - 10,
    )
    body = svc.prepare_asset_upload(_principal(), aid, "video/mp4", 8)
    assert body["asset_id"] != "ast_abcdefghijkl"
    assert svc.db.one("SELECT id FROM assets WHERE id=?", "ast_abcdefghijkl") is None


def test_assets_table_is_created_on_an_existing_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(CFG, "data_dir", tmp_path)
    path = tmp_path / "state.sqlite"
    first = DB(path)
    first.conn.execute("DROP TABLE assets")
    first.close()
    again = DB(path)
    assert again.one("SELECT name FROM sqlite_master WHERE type='table' AND name='assets'")
    again.close()


def test_put_stores_matching_bytes_and_rejects_a_second_use(svc: Service) -> None:
    aid = _seed(svc)
    prepared = svc.prepare_asset_upload(_principal(), aid, "video/mp4", len(_MP4))
    _SEEN.append(str(prepared))
    first = _put(prepared["upload"]["url"], _MP4, "image/png")
    assert first.status_code == 201
    assert first.json()["state"] == "ready"
    assert first.json()["sha256"] == hashlib.sha256(_MP4).hexdigest()
    assert first.json()["content_type"] == "video/mp4"
    key = f"alpha/{aid}/assets/{prepared['file']}"
    assert svc.store.objects[key][0] == _MP4
    second = _put(prepared["upload"]["url"], _MP4)
    assert second.status_code == 409
    assert second.json()["error"] == "upload already completed"
    audit = (CFG.audit_path).read_text(encoding="utf-8")
    assert "asset_upload" in audit
    assert prepared["upload"]["url"].rsplit("/", 1)[-1] not in audit
    assert "share.example" not in audit


@pytest.mark.parametrize(
    ("declared", "payload"),
    [
        ("video/mp4", _PNG),
        ("image/png", _MP4),
        ("video/mp4", _SVG),
        ("video/mp4", _GIF),
        ("video/mp4", _QT),
        ("video/webm", _MATROSKA),
        ("image/webp", b"not-a-webp-file!!"),
    ],
)
def test_put_rejects_bytes_that_do_not_match_the_declaration(svc: Service, declared: str, payload: bytes) -> None:
    aid = _seed(svc)
    prepared = svc.prepare_asset_upload(_principal(), aid, declared, len(payload))
    before = set(svc.store.objects)
    response = _put(prepared["upload"]["url"], payload)
    assert response.status_code == 415
    assert response.json()["error"] == f"file content does not match {declared}"
    assert set(svc.store.objects) == before
    assert svc.db.must("SELECT state FROM assets WHERE id=?", prepared["asset_id"])["state"] == "pending"
    assert prepared["upload"]["url"].rsplit("/", 1)[-1] not in response.text


def test_put_real_fixtures(svc: Service) -> None:
    aid = _seed(svc)
    for name, declared in (("tiny.mp4", "video/mp4"), ("tiny.webm", "video/webm"), ("poster.jpg", "image/jpeg")):
        data = (_FIXTURES / name).read_bytes()
        prepared = svc.prepare_asset_upload(_principal(), aid, declared, len(data))
        response = _put(prepared["upload"]["url"], data, "text/plain")
        assert response.status_code == 201, response.text
        assert response.json()["file"].endswith("." + prepared["file"].rsplit(".", 1)[-1])


def test_put_size_guards_store_nothing(svc: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    aid = _seed(svc)
    prepared = svc.prepare_asset_upload(_principal(), aid, "video/mp4", len(_MP4))
    path = urlparse(prepared["upload"]["url"]).path
    over = _raw_put(path, _MP4 + b"Z", [(b"content-length", str(len(_MP4) + 1).encode())])
    assert over[0] == 400
    assert b"size mismatch" in over[1]
    missing = _raw_put(path, _MP4, [(b"content-type", b"video/mp4")])
    assert missing[0] == 411
    monkeypatch.setattr(CFG, "asset_video_max_bytes", len(_MP4) - 1)
    too_big = _raw_put(path, _MP4, [(b"content-length", str(len(_MP4)).encode())])
    assert too_big[0] == 413
    assert svc.db.must("SELECT state FROM assets WHERE id=?", prepared["asset_id"])["state"] == "pending"
    assert not any("/assets/" in key for key in svc.store.objects)
    for status, payload in (over, missing, too_big):
        _SEEN.append(payload.decode())
        assert status in (400, 411, 413)


def test_put_expired_and_tampered_urls_are_404(svc: Service) -> None:
    aid = _seed(svc)
    prepared = svc.prepare_asset_upload(_principal(), aid, "video/mp4", len(_MP4))
    expired = sign({"u": prepared["asset_id"]}, -5)
    expired_response = _put(_SHARE + "/u/" + expired, _MP4)
    assert expired_response.status_code == 404
    assert expired_response.json()["error"] == "upload link expired or invalid"
    tampered = prepared["upload"]["url"][:-1] + ("A" if prepared["upload"]["url"][-1] != "A" else "B")
    tampered_response = _put(tampered, _MP4)
    assert tampered_response.status_code == 404
    assert tampered_response.json() == expired_response.json()
    other = _client().get("/u/" + expired)
    _note(other)
    assert other.status_code == 405


def test_put_storage_outage_is_a_fixed_503(svc: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    from botocore.exceptions import EndpointConnectionError

    aid = _seed(svc)
    prepared = svc.prepare_asset_upload(_principal(), aid, "video/mp4", len(_MP4))

    def _down(*_args: object, **_kwargs: object) -> str:
        raise EndpointConnectionError(endpoint_url="https://store.example")

    monkeypatch.setattr(svc.store, "put", _down)
    response = _put(prepared["upload"]["url"], _MP4)
    assert response.status_code == 503
    assert response.json() == {"error": "storage briefly unavailable, retry"}
    assert "store.example" not in response.text
    assert svc.db.must("SELECT state FROM assets WHERE id=?", prepared["asset_id"])["state"] == "pending"


def _ready(svc: Service, aid: str, data: bytes = _MP4, content_type: str = "video/mp4") -> dict[str, object]:
    prepared = svc.prepare_asset_upload(_principal(), aid, content_type, len(data))
    response = _put(str(prepared["upload"]["url"]), data)
    assert response.status_code == 201
    return prepared


def _share(svc: Service, aid: str) -> str:
    shared = svc.share(_principal(), aid)
    return str(shared["url"]).rstrip("/").rsplit("/", 1)[-1]


def test_asset_range_headers_and_isolation(svc: Service) -> None:
    aid = _seed(svc)
    other = _seed(svc, aid="art_media0002", workspace="alpha")
    prepared = _ready(svc, aid)
    foreign = _ready(svc, other)
    sid = _share(svc, aid)
    path = f"/s/{sid}/{prepared['file']}"
    client = _client()
    full = client.get(path)
    _note(full)
    assert full.status_code == 200
    assert full.content == _MP4
    assert full.headers["content-type"].startswith("video/mp4")
    assert full.headers["accept-ranges"] == "bytes"
    assert full.headers["cross-origin-resource-policy"] == "cross-origin"
    assert full.headers["x-content-type-options"] == "nosniff"
    assert full.headers["content-disposition"] == "inline"
    assert "sandbox" in full.headers["content-security-policy"]
    assert "set-cookie" not in {name.lower() for name in full.headers}
    partial = client.get(path, headers={"Range": "bytes=0-1"})
    _note(partial)
    assert partial.status_code == 206
    assert partial.headers["content-range"] == f"bytes 0-1/{len(_MP4)}"
    assert partial.content == _MP4[:2]
    suffix = client.get(path, headers={"Range": "bytes=-5"})
    _note(suffix)
    assert suffix.status_code == 206
    assert suffix.content == _MP4[-5:]
    past = client.get(path, headers={"Range": f"bytes={len(_MP4)}-"})
    _note(past)
    assert past.status_code == 416
    assert past.headers["content-range"] == f"bytes */{len(_MP4)}"
    multi = client.get(path, headers={"Range": "bytes=0-1,5-6"})
    _note(multi)
    assert multi.status_code == 200
    assert multi.content == _MP4
    if_range = client.get(path, headers={"Range": "bytes=0-1", "If-Range": full.headers["etag"]})
    _note(if_range)
    assert if_range.status_code == 200
    assert if_range.content == _MP4
    head = client.head(path)
    _note(head)
    assert head.status_code == 200
    assert head.content == b""
    assert head.headers["content-length"] == str(len(_MP4))
    cached = client.get(path, headers={"If-None-Match": full.headers["etag"]})
    _note(cached)
    assert cached.status_code == 304
    assert cached.content == b""
    missing = client.get(f"/s/{sid}/ast_zzzzzzzzzzzz.mp4")
    _note(missing)
    crossed = client.get(f"/s/{sid}/{foreign['file']}")
    _note(crossed)
    assert missing.status_code == 404
    assert crossed.status_code == 404
    assert missing.content == crossed.content
    preview = "prevmedia0001"
    svc.db.exec(
        "INSERT INTO short_links VALUES (?,?,?,?,?)",
        preview,
        aid,
        1,
        "preview",
        time.time() + 3600,
    )
    preview_ok = client.get(f"/p/{preview}/{prepared['file']}")
    _note(preview_ok)
    assert preview_ok.status_code == 200
    assert preview_ok.content == _MP4


def test_asset_paths_and_revocation_are_404(svc: Service) -> None:
    aid = _seed(svc)
    prepared = _ready(svc, aid)
    sid = _share(svc, aid)
    client = _client()
    unknown = client.get("/s/not-a-share/ast_abcdefghijkl.mp4")
    _note(unknown)
    assert unknown.status_code == 404
    for path in (
        f"/s/{sid}/..%2f..%2fx",
        f"/s/{sid}/ast_abcdefghijkl.mp4%00",
        f"/s/{sid}/{prepared['file']}/x",
    ):
        response = client.get(path)
        _note(response)
        assert response.status_code == 404
    svc.unshare(_principal(), aid)
    revoked = client.get(f"/s/{sid}/{prepared['file']}")
    _note(revoked)
    assert revoked.status_code == 404
    assert revoked.content == unknown.content
    sid_live = _share(svc, aid)
    svc.db.exec("UPDATE shares SET expires_at=? WHERE id=?", time.time() - 5, sid_live)
    expired = client.get(f"/s/{sid_live}/{prepared['file']}")
    _note(expired)
    assert expired.content == unknown.content
    confirm = svc.delete(_principal(), aid)
    svc.delete(_principal(), aid, str(confirm["confirm_token"]))
    assert svc.db.one("SELECT id FROM assets WHERE artifact_id=?", aid) is None
    assert not any(key.startswith(f"alpha/{aid}/") for key in svc.store.objects)
    gone = client.get(f"/s/{sid_live}/{prepared['file']}")
    _note(gone)
    assert gone.status_code == 404
    assert gone.content == unknown.content


def test_asset_read_outage_is_503_without_the_endpoint(svc: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    from botocore.exceptions import EndpointConnectionError

    aid = _seed(svc)
    prepared = _ready(svc, aid)
    sid = _share(svc, aid)

    def _down(*_args: object, **_kwargs: object) -> object:
        raise EndpointConnectionError(endpoint_url="https://store.example")

    monkeypatch.setattr(svc.store, "get_range", _down)
    response = _client().get(f"/s/{sid}/{prepared['file']}")
    _note(response)
    assert response.status_code == 503
    assert "store.example" not in response.text


def test_inspect_lists_ready_assets_and_export_warns(svc: Service) -> None:
    aid = _seed(svc)
    pending = svc.prepare_asset_upload(_principal(), aid, "image/png", len(_PNG))
    ready = _ready(svc, aid)
    inspected = svc.inspect(_principal(), aid)
    assert inspected["assets"] == [
        {
            "asset_id": ready["asset_id"],
            "file": ready["file"],
            "content_type": "video/mp4",
            "size": len(_MP4),
        }
    ]
    assert pending["asset_id"] not in {item["asset_id"] for item in inspected["assets"]}
    html = (
        f'<html><body><video controls poster="{pending["file"]}">'
        f'<source src="{ready["file"]}" type="video/mp4"></video></body></html>'
    ).encode()
    svc.store.put(FakeStore.prefix("alpha", aid, 1) + "index.html", html, "text/html")
    svc.db.exec(
        "UPDATE versions SET sha256=? WHERE artifact_id=? AND version=1",
        hashlib.sha256(html).hexdigest(),
        aid,
    )
    exported = svc.export(_principal(), aid)
    assert exported["self_contained"] is False
    assert exported["warning"] == ("2 hosted media files are not in the download; they play only from the share link")
    plain = _seed(svc, aid="art_plain0001")
    quiet = svc.export(_principal(), plain)
    assert quiet["self_contained"] is True
    assert "warning" not in quiet


def test_slashless_page_with_an_asset_name_redirects(svc: Service) -> None:
    html = b'<html><body><video controls><source src="ast_abcdefghijkl.mp4" type="video/mp4"></video></body></html>'
    aid = _seed(svc, html=html)
    sid = _share(svc, aid)
    client = _client()
    bare = client.get(f"/s/{sid}", follow_redirects=False)
    _note(bare)
    assert bare.status_code == 308
    assert bare.headers["location"] == f"/s/{sid}/"
    assert bare.headers["cache-control"] == "no-store"
    followed = client.get(f"/s/{sid}/")
    _note(followed)
    assert followed.status_code == 200
    assert b"ast_abcdefghijkl.mp4" in followed.content
    plain = _seed(svc, aid="art_plain0002")
    plain_sid = _share(svc, plain)
    unchanged = client.get(f"/s/{plain_sid}", follow_redirects=False)
    _note(unchanged)
    assert unchanged.status_code == 200


@pytest.mark.parametrize(
    "snippet",
    [
        '<video src="https://evil.example/a.mp4"></video>',
        '<video src="//evil.example/a.mp4"></video>',
        '<video src="javascript:alert(1)"></video>',
        '<source src="data:video/mp4;base64,AAAA"></source>',
        '<video poster="data:image/svg+xml;base64,PHN2Zz4="></video>',
        '<video poster="ast_abcdefghijkl.svg"></video>',
        '<video src="ast_abcdefghijkl.png"></video>',
        '<video autoplay onerror="alert(1)" onplay="alert(1)"><track src="x.vtt"></video>',
        '<video src="../ast_abcdefghijkl.mp4"></video>',
        '<video src="a/ast_abcdefghijkl.mp4"></video>',
        '<video src="/s/other/ast_abcdefghijkl.mp4"></video>',
    ],
)
def test_sanitizer_drops_unsafe_media_attributes(snippet: str) -> None:
    out = sanitize_html_document(f"<html><body>{snippet}<p>kept</p></body></html>")
    body = out.split("<body>", 1)[1].split("</body>", 1)[0]
    assert "evil.example" not in body
    assert "javascript:" not in body
    assert "data:" not in body
    assert "autoplay" not in body
    assert "onerror" not in body
    assert "onplay" not in body
    assert "<track" not in body
    assert "../" not in body
    assert "/s/other" not in body
    assert ".svg" not in body
    assert "kept" in body


def test_sanitizer_keeps_a_hosted_video_on_a_second_pass() -> None:
    once = sanitize_html_document(_PAGE)
    twice = sanitize_html_document(once)
    assert '<source src="ast_abcdefghijkl.mp4"' in twice
    assert 'poster="ast_abcdefghijkl.jpg"' in twice
    assert "controls" in twice
    assert "autoplay" not in twice
    assert "onplay" not in twice
    assert "watch" in twice
    assert 'src="ast_abcdefghijkl.mp4"' in sanitize_html_document(twice)


@pytest.mark.asyncio
async def test_publish_page_keeps_hosted_video_markup() -> None:
    result = await publish_page(fmt="html", display_name="Clip", html=_PAGE)
    stored = result.files["index.html"].decode()
    assert "<video" in stored
    assert 'src="ast_abcdefghijkl.mp4"' in stored
    assert "autoplay" not in stored


def test_markdown_share_strips_raw_video() -> None:
    source = '# Clip\n\n<video poster="ast_abcdefghijkl.jpg"><source src="ast_abcdefghijkl.mp4" type="video/mp4">fallback</video>\n'
    page = markdown_share_html(source.encode(), title="Clip", style="house").decode()
    assert "<video" not in page
    assert "<source" not in page
    assert "fallback" in page


@pytest.mark.parametrize("fmt", ["pdf", "docx", "xlsx"])
def test_markdown_exports_do_not_emit_a_raw_video_tag(fmt: str) -> None:
    body = '# Clip\n\n<video poster="ast_abcdefghijkl.jpg"><source src="ast_abcdefghijkl.mp4"></video>\n\n[clip](ast_abcdefghijkl.mp4)\n'
    rendered = get_renderer(fmt).render(title="Clip", body=body)
    for name, data in rendered.files.items():
        if name.endswith(".md"):
            continue
        assert b"<video" not in data
        assert b"<source" not in data


def _raw_put(path: str, body: bytes, headers: list[tuple[bytes, bytes]]) -> tuple[int, bytes]:
    async def _run() -> tuple[int, bytes]:
        messages: list[dict[str, object]] = []
        sent = {"done": False}

        async def receive() -> dict[str, object]:
            if sent["done"]:
                return {"type": "http.disconnect"}
            sent["done"] = True
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message: dict[str, object]) -> None:
            messages.append(message)

        scope = {
            "type": "http",
            "asgi": {"spec_version": "2.3", "version": "3.0"},
            "http_version": "1.1",
            "method": "PUT",
            "scheme": "https",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": headers,
            "client": ("203.0.113.8", 443),
            "server": ("share.example", 443),
        }
        await server.preview_app(scope, receive, send)
        start = next(message for message in messages if message["type"] == "http.response.start")
        payload = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
        return int(start["status"]), payload  # type: ignore[arg-type]

    return asyncio.run(_run())
