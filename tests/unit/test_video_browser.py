"""Chromium plays hosted MP4 and WebM from a share link, then loses them on unshare."""

from __future__ import annotations

import asyncio
import logging
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import Page, sync_playwright
from starlette.testclient import TestClient
from tests.unit.test_server import FakeStore

import artifactsmith.server as server
from artifactsmith.config import CFG
from artifactsmith.service import ALL_PERMS, Service

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.fixture
def svc(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Service]:
    monkeypatch.setattr("artifactsmith.service.Store", FakeStore)
    monkeypatch.setattr(CFG, "share_url", "https://share.example")
    monkeypatch.setattr("artifactsmith.server.CFG.data_dir", tmp_path)
    monkeypatch.setattr("artifactsmith.server.CFG.secrets_dir", tmp_path / "secrets")
    (tmp_path / "secrets").mkdir(parents=True, exist_ok=True)

    async def _no_model(*_args: object, **_kwargs: object) -> str:
        raise AssertionError("model should not be called")

    monkeypatch.setattr("artifactsmith.llm.call", _no_model)
    service = Service()
    server.SVC = service
    yield service
    server.SVC = None


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _principal() -> dict[str, object]:
    return {"id": "tok_1", "name": "agent", "workspace": "alpha", "perms": set(ALL_PERMS)}


def _page(mp4: str, webm: str, poster: str) -> str:
    return f"""<!DOCTYPE html><html><head><title>Clip</title></head><body>
<video id="mp4" controls preload="metadata" playsinline muted poster="{poster}">
<source src="{mp4}" type="video/mp4"></video>
<video id="webm" controls preload="metadata" playsinline muted>
<source src="{webm}" type="video/webm"></video>
</body></html>
"""


def test_chromium_plays_hosted_video_and_unshare_cuts_it_off(svc: Service) -> None:
    principal = _principal()
    created = svc.publish(
        principal, display_name="Clip", slug="clip", html="<html><body><p>placeholder</p></body></html>"
    )
    asyncio.run(svc._run_job(str(created["job_id"])))
    aid = str(created["artifact_id"])
    client_app = TestClient(server.preview_app)
    uploaded: dict[str, str] = {}
    for name, content_type, key in (
        ("tiny.mp4", "video/mp4", "mp4"),
        ("tiny.webm", "video/webm", "webm"),
        ("poster.jpg", "image/jpeg", "poster"),
    ):
        data = (_FIXTURES / name).read_bytes()
        prepared = svc.prepare_asset_upload(principal, aid, content_type, len(data))
        path = str(prepared["upload"]["url"]).split("/u/", 1)[1]
        response = client_app.put("/u/" + path, content=data)
        assert response.status_code == 201, response.text
        uploaded[key] = str(prepared["file"])
    follow = svc.publish(
        principal,
        artifact_id=aid,
        base_version=1,
        display_name="Clip",
        html=_page(uploaded["mp4"], uploaded["webm"], uploaded["poster"]),
    )
    asyncio.run(svc._run_job(str(follow["job_id"])))
    shared = svc.share(principal, aid)
    sid = str(shared["url"]).rstrip("/").rsplit("/", 1)[-1]
    port = _free_port()
    origin = f"http://127.0.0.1:{port}"
    records: list[str] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record.getMessage())

    handler = _Capture()
    logger = logging.getLogger("artifactsmith.assets")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    config = uvicorn.Config(server.preview_app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    instance = uvicorn.Server(config)
    thread = threading.Thread(target=instance.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not instance.started and time.time() < deadline:
        time.sleep(0.05)
    assert instance.started
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path="/usr/bin/chromium",
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"],
            )
            context = browser.new_context(
                viewport={"width": 390, "height": 844},
                is_mobile=True,
                has_touch=True,
            )
            page = context.new_page()
            console: list[str] = []
            page.on("console", lambda message: console.append(message.text))
            try:
                _assert_playback(page, origin, sid, uploaded, records, svc, aid, console)
            finally:
                browser.close()
    finally:
        logger.removeHandler(handler)
        instance.should_exit = True
        thread.join(timeout=5)


def _assert_playback(
    page: Page,
    origin: str,
    sid: str,
    uploaded: dict[str, str],
    records: list[str],
    svc: Service,
    aid: str,
    console: list[str],
) -> None:
    statuses: list[tuple[str, int]] = []
    page.on("response", lambda response: statuses.append((response.url, response.status)))
    opened = page.goto(f"{origin}/s/{sid}")
    assert opened is not None
    assert any(status == 308 for _url, status in statuses)
    assert page.url.endswith("/")
    try:
        page.wait_for_function(
            """() => [...document.querySelectorAll('video')].every(
                (video) => video.readyState >= 2 && video.duration > 0 && video.videoWidth > 0 && video.error === null
            )""",
            timeout=20000,
        )
    except Exception as exc:
        media = page.evaluate(
            """() => [...document.querySelectorAll('video')].map((video) => ({
                id: video.id,
                ready: video.readyState,
                width: video.videoWidth,
                duration: video.duration,
                error: video.error && (video.error.code + ' ' + (video.error.message || ''))
            }))"""
        )
        raise AssertionError(media) from exc
    state = page.evaluate(
        """() => ({
            scripts: document.scripts.length,
            poster: document.querySelector('#mp4').getAttribute('poster'),
            paused: [...document.querySelectorAll('video')].every((video) => video.paused),
            count: document.querySelectorAll('video').length
        })"""
    )
    assert state["scripts"] == 0
    assert state["count"] == 2
    assert state["paused"] is True
    assert state["poster"] == uploaded["poster"]
    assert any(uploaded["poster"] in url and status == 200 for url, status in statuses)
    page.evaluate(
        """() => {
            document.querySelectorAll('video').forEach((video) => {
                video.muted = true;
                const pending = video.play();
                pending.then(
                    () => { video.dataset.play = 'ok'; },
                    (error) => { video.dataset.play = String(error); }
                );
            });
        }"""
    )
    page.wait_for_timeout(1000)
    played = page.evaluate(
        """() => [...document.querySelectorAll('video')].map((video) => ({
            time: video.currentTime, paused: video.paused, muted: video.muted,
            duration: video.duration, play: video.dataset.play || '',
            error: video.error && video.error.message
        }))"""
    )
    assert all(item["time"] > 0 for item in played), played
    page.evaluate("() => { document.querySelectorAll('video').forEach((video) => { video.currentTime = 1; }); }")
    try:
        page.wait_for_function(
            "() => [...document.querySelectorAll('video')].every((video) => video.currentTime >= 0.9)",
            timeout=5000,
        )
    except Exception as exc:
        state = page.evaluate(
            """() => [...document.querySelectorAll('video')].map((video) => ({
                time: video.currentTime, duration: video.duration, seeking: video.seeking,
                seekable: video.seekable.length, ready: video.readyState
            }))"""
        )
        raise AssertionError(state) from exc
    assert any("status=206" in line for line in records)
    assert not any("Content Security Policy" in line or "Content-Security-Policy" in line for line in console)
    svc.unshare({"id": "tok_1", "name": "agent", "workspace": "alpha", "perms": {"share"}}, aid)
    reloaded = page.goto(f"{origin}/s/{sid}/")
    assert reloaded is not None and reloaded.status == 404
    missing = page.goto(f"{origin}/s/{sid}/{uploaded['mp4']}")
    assert missing is not None and missing.status == 404
