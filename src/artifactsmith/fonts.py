"""Self-hosted house fonts. The three files are the Latin subsets named in the package."""

from __future__ import annotations

import hashlib
import re
from importlib.resources import files

# Latin unicode-range from @fontsource-variable public-sans and
# atkinson-hyperlegible-mono 5.3.1 (wght.css). Both subsets use this range.
_LATIN_RANGE = (
    "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,"
    "U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
)

PUBLIC_SANS = "Public Sans"
ATKINSON = "Atkinson Hyperlegible Mono"
_FONT_DIR = "fonts"
_HEAD_END = re.compile(rb"</head>", re.I)


class FontFile:
    """One packaged woff2 and the name it is served under."""

    def __init__(self, filename: str, digest: str, family: str, style: str, prefix: str) -> None:
        self.filename = filename
        self.digest = digest
        self.family = family
        self.style = style
        self.served = f"{prefix}.{digest[:8]}.woff2"

    def read(self) -> bytes:
        data = files("artifactsmith").joinpath(_FONT_DIR, self.filename).read_bytes()
        got = hashlib.sha256(data).hexdigest()
        if got != self.digest:
            raise RuntimeError(f"bundled font hash mismatch for {self.filename}")
        return data


# Fixed allow-list. The served name is the family prefix plus the first 8 hex of sha256.
FONTS: tuple[FontFile, ...] = (
    FontFile(
        "public-sans-latin-wght-normal.woff2",
        "5ed4d31c988e73b258894244f209069ebe77dc7e564861954b21198b6de90d68",
        PUBLIC_SANS,
        "normal",
        "public-sans",
    ),
    FontFile(
        "public-sans-latin-wght-italic.woff2",
        "16dc93252adb78785ae56a6465494f73b604b39817760ea92bd4046521bb5a35",
        PUBLIC_SANS,
        "italic",
        "public-sans",
    ),
    FontFile(
        "atkinson-hyperlegible-mono-latin-wght-normal.woff2",
        "2706b1ee4f452e744ea91f7e4908cbde9c5d35521bf5ffffc71a382a2de89613",
        ATKINSON,
        "normal",
        "atkinson-hyperlegible-mono",
    ),
)

_BY_SERVED: dict[str, FontFile] = {item.served: item for item in FONTS}
_BY_FILE: dict[str, FontFile] = {item.filename: item for item in FONTS}

FONT_HEADERS: dict[str, str] = {
    "Content-Type": "font/woff2",
    "Cache-Control": "public, max-age=31536000, immutable",
    "Access-Control-Allow-Origin": "*",
    "Cross-Origin-Resource-Policy": "cross-origin",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'",
}


def font_bytes(name: str) -> bytes | None:
    """Bytes for one allow-listed served name. Any other name is None."""
    item = _BY_SERVED.get(name)
    if item is None or name != item.served:
        return None
    return item.read()


def bundled_font_for_url(url: str) -> bytes | None:
    """Font bytes when ``url`` names one packaged file. Every other URL is None."""
    prefix = "am-font:"
    if not url.startswith(prefix):
        return None
    item = _BY_FILE.get(url[len(prefix) :])
    if item is None:
        return None
    return item.read()


# WeasyPrint 70 accepts one weight per @font-face, not a 100 900 range.
_PDF_WEIGHTS = (400, 700)


def pdf_font_css() -> str:
    """@font-face rules whose src the PDF fetcher can read. No remote URL.

    Each packaged file is declared twice, at regular (400) and bold (700).
    """
    parts: list[str] = []
    for item in FONTS:
        for weight in _PDF_WEIGHTS:
            parts.append(
                "@font-face{"
                f'font-family:"{item.family}";font-style:{item.style};font-weight:{weight};'
                f'src:url("am-font:{item.filename}") format("woff2")'
                "}"
            )
    return "".join(parts)


def _face(item: FontFile) -> str:
    return (
        "@font-face{"
        f'font-family:"{item.family}";font-style:{item.style};font-weight:100 900;'
        "font-display:swap;"
        f'src:url("/s/_fonts-assets/{item.served}") format("woff2");'
        f"unicode-range:{_LATIN_RANGE}"
        "}"
    )


def inject_fonts(html: bytes) -> bytes:
    """Insert @font-face for families this document names. Other documents stay as they are.

    Runs after the sanitizer, which drops ``<link>`` and ``@font-face`` from stored pages.
    """
    try:
        text = html.decode("utf-8")
    except UnicodeError:
        return html
    want_sans = PUBLIC_SANS in text
    want_mono = ATKINSON in text
    if not want_sans and not want_mono:
        return html
    match = _HEAD_END.search(html)
    if match is None:
        return html
    faces: list[str] = []
    preload = b""
    if want_sans:
        upright = FONTS[0]
        italic = FONTS[1]
        faces.append(_face(upright))
        faces.append(_face(italic))
        preload = (
            f'<link rel="preload" as="font" type="font/woff2" href="/s/_fonts-assets/{upright.served}" crossorigin>'
        ).encode("ascii")
    if want_mono:
        faces.append(_face(FONTS[2]))
    block = preload + b"<style>" + "".join(faces).encode("ascii") + b"</style>"
    start = match.start()
    return html[:start] + block + html[start:]
