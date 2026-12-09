"""Hosted video and poster files for an HTML artifact.

Bytes are uploaded with PUT to a signed URL. A page names a file as
``ast_<id>.<ext>`` and the share origin serves that file for the same artifact.
"""

from __future__ import annotations

import re

from .config import CFG
from .store import Store

UPLOAD_TTL_S = 900

# content_type -> (kind, extension)
ASSET_TYPES: dict[str, tuple[str, str]] = {
    "video/mp4": ("video", "mp4"),
    "video/webm": ("video", "webm"),
    "image/png": ("image", "png"),
    "image/jpeg": ("image", "jpg"),
    "image/webp": ("image", "webp"),
}

VIDEO_EXT = frozenset({"mp4", "webm"})
IMAGE_EXT = frozenset({"png", "jpg", "webp"})
_MP4_BRANDS = frozenset({b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"M4V ", b"dash"})

FILE_RE = re.compile(r"^(ast_[a-z2-7]{12})\.(mp4|webm|png|jpg|webp)$")
ASSET_FILE_RE = re.compile(r"ast_[a-z2-7]{12}\.(mp4|webm|png|jpg|webp)\Z")
ASSET_REF_RE = re.compile(r"ast_[a-z2-7]{12}\.(?:mp4|webm|png|jpg|webp)")
ASSET_BYTES_RE = re.compile(rb"ast_[a-z2-7]{12}\.(?:mp4|webm|png|jpg|webp)")


def kind_cap(kind: str) -> int:
    if kind == "video":
        return int(CFG.asset_video_max_bytes)
    return int(CFG.asset_image_max_bytes)


def hosted_media_count(text: str) -> int:
    return len(set(ASSET_REF_RE.findall(text)))


def object_key(workspace: str, artifact_id: str, file_name: str) -> str:
    return Store.prefix(workspace, artifact_id) + "assets/" + file_name


def detect_media(data: bytes) -> str | None:
    """Content type from magic bytes, or None when the bytes are not an allowed file."""
    if len(data) >= 12 and data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand == b"qt  " or brand not in _MP4_BRANDS:
            return None
        return "video/mp4"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        head = data[:64]
        if b"matroska" in head or b"webm" not in head:
            return None
        return "video/webm"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None
