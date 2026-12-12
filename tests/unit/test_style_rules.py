"""Design rules for every style. Editorial and playful may use a warm palette."""

from __future__ import annotations

import hashlib
import importlib.resources
import re
from pathlib import Path

import pytest
import tinycss2
from starlette.testclient import TestClient

from artifactsmith import builder
from artifactsmith.fonts import ATKINSON, FONTS, NEWSREADER, font_bytes, inject_fonts
from artifactsmith.layout.css import (
    GRAPHIC_PAIRS,
    HAIRLINES,
    SHARED_TEXT_PAIRS,
    UI_PAIRS,
    sheet_extra,
    stylesheet,
)
from artifactsmith.layout.model import CALL_LABELS
from artifactsmith.layout.prompt import _EXAMPLE
from artifactsmith.layout.render import render_layout
from artifactsmith.markdown_view import markdown_share_html
from artifactsmith.renderers.docx_renderer import DocxRenderer
from artifactsmith.renderers.html_export import EXPORT_CSP
from artifactsmith.renderers.md_parse import blocks_to_simple_html, parse_blocks
from artifactsmith.renderers.pdf import DenyAllURLFetcher, PdfRenderer
from artifactsmith.renderers.xlsx import XlsxRenderer
from artifactsmith.server import CSP, preview_app
from artifactsmith.share_credit import CREDIT_TEXT
from artifactsmith.styles import _QUALITY, STYLES

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "tests" / "fixtures" / "style_samples"


def _css(style: str) -> str:
    return stylesheet(style) + sheet_extra()


CSS = _css("house")
_MAIN_CSP = CSP.replace("font-src 'self' data:", "font-src data:", 1)
_BANNED = (
    "Inter",
    "Roboto",
    "Poppins",
    "Montserrat",
    "Open Sans",
    "Lato",
    "Archivo",
    "DM Sans",
    "Manrope",
    "Plus Jakarta Sans",
    "Space Grotesk",
    "Geist",
    "Funnel",
    "Instrument Serif",
    "Playfair",
    "Fraunces",
)
_HYPE = ("Unlock", "Empower", "Seamless", "Elevate", "Supercharge", "Effortless")
_FORBIDDEN_BORDER = frozenset({"h1", "h2", "asl-hero", "asl-callout", "asl-quote", "asl-title"})
_SIDE_PROPS = frozenset(
    {
        "border",
        "border-left",
        "border-right",
        "border-inline",
        "border-inline-start",
        "border-inline-end",
        "border-left-width",
        "border-right-width",
        "border-inline-width",
        "border-inline-start-width",
        "border-inline-end-width",
    }
)


def _pages(style: str = "house") -> list[str]:
    out: list[str] = []
    for path in sorted(SAMPLES.glob("*.md")):
        page = markdown_share_html(path.read_bytes(), title=path.stem, style=style)
        out.append(page.decode("utf-8"))
    assert len(out) == 4
    return out


def _channel(value: int) -> float:
    raw = value / 255
    if raw <= 0.04045:
        return raw / 12.92
    return ((raw + 0.055) / 1.055) ** 2.4


def _contrast(fore: str, back: str) -> float:
    def lum(color: str) -> float:
        raw = color.lstrip("#")
        red, green, blue = (int(raw[i : i + 2], 16) for i in (0, 2, 4))
        return 0.2126 * _channel(red) + 0.7152 * _channel(green) + 0.0722 * _channel(blue)

    hi, lo = max(lum(fore), lum(back)), min(lum(fore), lum(back))
    return (hi + 0.05) / (lo + 0.05)


def _rules(css: str, media: str | None = None) -> list[tuple[str | None, str, list[tinycss2.ast.Declaration]]]:
    nodes = tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True)
    return list(_walk(nodes, media))


def _walk(
    nodes: list[tinycss2.ast.Node], media: str | None
) -> list[tuple[str | None, str, list[tinycss2.ast.Declaration]]]:
    found: list[tuple[str | None, str, list[tinycss2.ast.Declaration]]] = []
    for node in nodes:
        if node.type == "qualified-rule":
            selector = tinycss2.serialize(node.prelude).strip()
            decls = [
                item
                for item in tinycss2.parse_declaration_list(node.content, skip_whitespace=True)
                if item.type == "declaration"
            ]
            found.append((media, selector, decls))
        elif node.type == "at-rule" and node.lower_at_keyword == "media" and node.content is not None:
            query = tinycss2.serialize(node.prelude)
            inner = tinycss2.parse_rule_list(node.content, skip_comments=True, skip_whitespace=True)
            found.extend(_walk(inner, query))
    return found


def _subjects(selector: str) -> list[str]:
    return [part.strip().split()[-1] for part in selector.split(",") if part.strip()]


def _classes(compound: str) -> set[str]:
    plain = compound.split("::", 1)[0]
    return set(re.findall(r"\.([A-Za-z_][\w-]*)", plain))


def _element(compound: str) -> str:
    plain = compound.split("::", 1)[0].split(":", 1)[0]
    match = re.match(r"([a-z]+)", plain)
    return match.group(1) if match else ""


def _px(value: str) -> list[float]:
    found = [float(item) for item in re.findall(r"(-?\d*\.?\d+)px", value)]
    if not found and value.strip() in {"0", "none"}:
        return [0.0]
    return found


def _value(decl: tinycss2.ast.Declaration) -> str:
    return tinycss2.serialize(decl.value).strip()


@pytest.mark.parametrize("style", STYLES)
def test_r1_no_pills_or_eyebrows(style: str) -> None:
    for page in _pages(style):
        assert "\u00b7" not in page
        assert not re.search(r'class="[^"]*\b(?:eyebrow|kicker|overline)\b', page)
    compact = _css(style).replace(" ", "")
    assert "text-transform:uppercase" not in compact
    assert "border-radius:999px" not in compact


@pytest.mark.parametrize("style", STYLES)
def test_r2_emphasis_is_underline_and_mark(style: str) -> None:
    css = _css(style)
    strong = [decls for _media, selector, decls in _rules(css) if selector.replace(" ", "") == "strong"]
    assert strong
    text = "".join(f"{item.name}:{_value(item)};" for item in strong[0])
    assert "text-decoration:" in text
    assert "text-decoration-color:" in text
    assert any(selector.replace(" ", "").startswith("mark") for _m, selector, _d in _rules(css))
    for _media, selector, decls in _rules(css):
        if _element(_subjects(selector)[0]) != "strong" and "strong" not in _classes(_subjects(selector)[0]):
            continue
        names = {item.name for item in decls}
        if "color" in names:
            assert "text-decoration" in names


def _title_rule(selector: str, decl: tinycss2.ast.Declaration) -> bool:
    """Editorial and swiss keep one rule under the title. It is at most 2px."""
    if decl.name != "border-bottom":
        return False
    compounds = _subjects(selector)
    if len(compounds) != 1 or _classes(compounds[0]) != {"asl-title"}:
        return False
    widths = _px(_value(decl))
    return bool(widths) and max(widths) <= 2


@pytest.mark.parametrize("style", STYLES)
def test_r3_borders_are_thin_and_headings_have_no_rules(style: str) -> None:
    for media, selector, decls in _rules(_css(style)):
        for decl in decls:
            if decl.name in _SIDE_PROPS or decl.name.endswith("-width") and "border" in decl.name:
                widths = _px(_value(decl))
                assert widths, decl.name
                assert max(widths) <= 2, (style, selector, decl.name, _value(decl))
            if decl.name not in {"border-top", "border-bottom", "border-top-width", "border-bottom-width"}:
                continue
            if _title_rule(selector, decl):
                continue
            for compound in _subjects(selector):
                hit = _element(compound) in {"h1", "h2"} or _classes(compound) & _FORBIDDEN_BORDER
                assert not hit, (style, selector, decl.name)
        if style != "house" or (media and "print" in media):
            continue
        if selector.replace(" ", "") != ".asl-stat":
            continue
        for compound in _subjects(selector):
            if _classes(compound) != {"asl-stat"} or _element(compound):
                continue
            for decl in decls:
                if decl.name == "background" or decl.name.startswith("background"):
                    raise AssertionError(selector)
                if (
                    decl.name == "border"
                    or decl.name.startswith("border-")
                    and not decl.name.startswith("border-radius")
                ):
                    assert decl.name == "border-top", decl.name
                    assert _px(_value(decl)) == [1.0]


@pytest.mark.parametrize("style", STYLES)
def test_r4_fonts_are_self_hosted(style: str) -> None:
    css = _css(style)
    blob = css + "\n" + builder.SYSTEM
    for name in _BANNED:
        assert re.search(rf"\b{re.escape(name)}\b", blob, re.I) is None
    raw = css.encode("utf-8") + b"<head></head>"
    injected = inject_fonts(raw)
    if style == "bold":
        assert injected == raw
        return
    text = injected.decode("ascii")
    faces = text.count("@font-face{")
    expected = {"house": 3, "editorial": 2, "playful": 2, "swiss": 2, "terminal": 1}
    assert faces == expected[style]
    assert text.count("font-display:swap") == faces
    assert text.count('rel="preload" as="font" type="font/woff2"') == 1
    assert "crossorigin" in text
    urls = re.findall(r'url\("([^"]+)"\)', text)
    assert urls
    assert all(item.startswith("/s/_fonts-assets/") for item in urls)
    assert "http" not in text
    assert "url(data:" not in text
    if style == "house":
        assert "Public Sans" in builder.SYSTEM
        assert ATKINSON in builder.SYSTEM
    if style == "editorial":
        assert NEWSREADER in css
    if style in {"playful", "swiss"}:
        assert "Public Sans" in css
    if style == "terminal":
        assert ATKINSON in css


@pytest.mark.parametrize("style", STYLES)
def test_r5_contrast_and_accent_hue(style: str) -> None:
    import colorsys

    for fore, back in UI_PAIRS[style]:
        assert _contrast(fore, back) >= 3.0, (style, fore, back)
    for fore, back in GRAPHIC_PAIRS[style]:
        assert _contrast(fore, back) >= 3.0, (style, fore, back)
    for fore, back in SHARED_TEXT_PAIRS:
        assert _contrast(fore, back) >= 4.5, (style, fore, back)
    cool = {"house": "0d5c75", "bold": "0d5c75", "terminal": "6cc3d9"}
    if style not in cool:
        return
    red, green, blue = (int(cool[style][i : i + 2], 16) / 255 for i in (0, 2, 4))
    hue = colorsys.rgb_to_hls(red, green, blue)[0] * 360
    assert 170 <= hue <= 230


@pytest.mark.parametrize("style", STYLES)
def test_r6_no_glass_shadow_or_emoji(style: str) -> None:
    css = _css(style)
    compact = css.replace(" ", "")
    assert "gradient(" not in compact
    assert "backdrop-filter" not in compact
    assert "blur(" not in compact
    assert "rotate(" not in compact
    for _media, _selector, decls in _rules(css):
        for decl in decls:
            if decl.name == "box-shadow":
                assert _value(decl) == "none"
            if "radius" in decl.name:
                assert _px(_value(decl))
                assert max(_px(_value(decl))) <= 8
    banned = re.compile("[\U0001f300-\U0001faff\u2728\u2b50]")
    assert banned.search(css) is None
    for page in _pages(style):
        assert banned.search(page) is None


@pytest.mark.parametrize("style", STYLES)
def test_r7_no_motion(style: str) -> None:
    css = _css(style)
    assert "prefers-reduced-motion" in css
    for media, selector, decls in _rules(css):
        for decl in decls:
            if decl.name not in {"transition", "animation"}:
                continue
            assert media and "prefers-reduced-motion" in media
            assert _value(decl) == "none", (selector, decl.name)


@pytest.mark.parametrize("style", STYLES)
def test_r8_no_decoration_numbering(style: str) -> None:
    for page in _pages(style):
        assert 'class="sec"' not in page
        assert 'class="idx"' not in page
        assert "sticker" not in page
    for _media, _selector, decls in _rules(_css(style)):
        for decl in decls:
            if decl.name != "content":
                continue
            value = _value(decl)
            assert not re.search(r"[●•·\[\]$]", value), (style, value)
    if style != "house":
        return
    tops: list[str] = []
    for media, selector, decls in _rules(_css(style)):
        if media and "print" in media:
            continue
        if selector.replace(" ", "") != ".asl-stat":
            continue
        for decl in decls:
            if decl.name.startswith("background"):
                raise AssertionError(decl.name)
            if decl.name.startswith("border") and not decl.name.startswith("border-radius"):
                assert decl.name == "border-top"
                tops.append(_value(decl))
    assert any(item.startswith("1px") for item in tops)


def test_r9_no_hype_in_boilerplate() -> None:
    blob = " ".join(CALL_LABELS.values()) + CREDIT_TEXT + _EXAMPLE + _QUALITY
    for word in _HYPE:
        assert word.lower() not in blob.lower()
    assert " — " not in blob


def test_r10_no_script_and_csp_font_src_only() -> None:
    for page in _pages():
        assert "<script" not in page.lower()
        assert not re.search(r"\son[a-z]+=", page, re.I)
    assert CSP == _MAIN_CSP.replace("font-src data:", "font-src 'self' data:", 1)
    assert EXPORT_CSP == (
        "default-src 'none'; script-src 'none'; style-src 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; "
        "media-src 'self'"
    )
    assert CSP.count("font-src") == 1


def test_r11_fonts_are_served_and_packaged() -> None:
    client = TestClient(preview_app)
    headers = {
        "content-type": "font/woff2",
        "cache-control": "public, max-age=31536000, immutable",
        "access-control-allow-origin": "*",
        "cross-origin-resource-policy": "cross-origin",
        "x-content-type-options": "nosniff",
        "content-security-policy": "default-src 'none'",
    }
    for item in FONTS:
        response = client.get(f"/s/_fonts-assets/{item.served}")
        assert response.status_code == 200
        for key, value in headers.items():
            assert response.headers[key] == value
        assert "set-cookie" not in response.headers
        assert hashlib.sha256(response.content).hexdigest() == item.digest
        head = client.head(f"/s/_fonts-assets/{item.served}")
        assert head.status_code == 200
        assert head.headers["content-type"] == "font/woff2"
        denied = client.options(f"/s/_fonts-assets/{item.served}")
        assert denied.status_code == 405
        packaged = importlib.resources.files("artifactsmith").joinpath("fonts", item.filename).read_bytes()
        assert hashlib.sha256(packaged).hexdigest() == item.digest
        assert font_bytes(item.served) == packaged
    bad = [
        "/s/_fonts-assets/public-sans.00000000.woff2",
        "/s/_fonts-assets/%2e%2e",
        "/s/_fonts-assets/%2f",
        f"/s/_fonts-assets/{FONTS[0].served}/",
        f"/s/_fonts-assets/{FONTS[0].served}?x=1",
    ]
    for path in bad:
        missed = client.get(path)
        assert missed.status_code == 404
        assert FONTS[0].served.encode() not in missed.content
    assert (ROOT / "licenses" / "OFL-public-sans.txt").is_file()
    assert (ROOT / "licenses" / "OFL-atkinson-hyperlegible-mono.txt").is_file()
    assert (ROOT / "licenses" / "OFL-newsreader.txt").is_file()
    assert "SIL Open Font License" in (ROOT / "licenses" / "OFL-newsreader.txt").read_text(encoding="utf-8")
    plain = b"<html><head></head><body><p>No bundled family here.</p></body></html>"
    assert inject_fonts(plain) is plain


def test_r12_styles_use_the_audited_palette() -> None:
    markers = {
        "bold": "--accent:#0d5c75",
        "editorial": "--accent:#8f1d1d",
        "playful": "--accent:#d9402e",
        "terminal": "--accent:#6cc3d9",
        "swiss": "--accent:#b3261e",
    }
    for name, marker in markers.items():
        css = stylesheet(name)
        assert marker in css
        assert "linear-gradient" not in css
        assert len(css.encode()) < 8192
    house = stylesheet("house")
    assert "--accent:#0d5c75" in house
    assert "#12304a" not in house
    assert len(house.encode()) < 8192


def _norm(color: str) -> str:
    raw = color.lower()
    if len(raw) == 4:
        return "#" + "".join(ch * 2 for ch in raw[1:])
    return raw


@pytest.mark.parametrize("style", STYLES)
def test_every_declared_color_has_a_contrast_pair(style: str) -> None:
    from artifactsmith.layout.css import BADGE_PAIRS, CONTRAST_PAIRS

    found = {_norm(item) for item in re.findall(r"#[0-9a-fA-F]{3,8}\b", _css(style))}
    covered: set[str] = set()
    groups = [CONTRAST_PAIRS[style], UI_PAIRS[style], GRAPHIC_PAIRS[style], SHARED_TEXT_PAIRS]
    if style == "house":
        groups.append(BADGE_PAIRS)
    for group in groups:
        for fore, back in group:
            covered.add(_norm(fore))
            covered.add(_norm(back))
    covered.update(_norm(item) for item in HAIRLINES[style])
    assert found <= covered


@pytest.mark.parametrize("style", STYLES)
def test_samples_keep_links_charts_diagrams_tables_and_code(style: str) -> None:
    report, flow, callout, dashboard = _pages(style)
    assert "https://example.com/checklist" in report
    assert "<table" in report
    assert "asl-code" in report
    if style == "terminal":
        assert 'class="prompt">$ </span>' in report
    else:
        assert 'class="prompt"' not in report
    assert "<svg" in flow
    assert "Agent sends content" in flow
    assert "asl-callout" in callout
    assert "asl-quote" in callout
    assert "asl-timeline" in callout
    assert "asl-steps" in callout
    assert "asl-chart" in dashboard
    assert "asl-stat" in dashboard
    image, notes = render_layout("# T\n\n![Mark](https://example.com/mark.png)\n", style=style, title="T")
    assert notes == []
    assert "asl-fig" in image
    assert "https://example.com/mark.png" in image


def _pdf_bytes(data: bytes) -> bytes:
    import zlib

    parts = [data]
    cursor = 0
    while True:
        start = data.find(b"stream", cursor)
        if start < 0:
            break
        if data[start : start + 6] != b"stream":
            cursor = start + 1
            continue
        body = start + 6
        if data[body : body + 1] == b"\n":
            body += 1
        end = data.find(b"endstream", body)
        if end < 0:
            break
        try:
            parts.append(zlib.decompress(data[body:end]))
        except zlib.error:
            pass
        cursor = end + len(b"endstream")
    return b"\n".join(parts)


def test_r13_pdf_embeds_house_fonts_and_draws_mermaid() -> None:
    report = (SAMPLES / "1-report.md").read_text(encoding="utf-8")
    pdf = PdfRenderer().render(title="Release readiness", body=report).files["document.pdf"]
    text = _pdf_bytes(pdf)
    assert b"Public Sans" in text
    assert b"Atkinson Hyperlegible Mono" in text or b"Atkinson-Hyperlegible-Mono" in text
    flow = (SAMPLES / "2-flow.md").read_text(encoding="utf-8")
    html = blocks_to_simple_html("Flow", parse_blocks(flow))
    assert "<svg" in html
    assert "Agent sends content" in html
    drawn = PdfRenderer().render(title="Flow", body=flow).files["document.pdf"]
    painted = _pdf_bytes(drawn)
    assert b" m\n" in painted
    assert b" TJ\n" in painted
    try:
        DenyAllURLFetcher().fetch("https://example.com/x.png")
    except ValueError as exc:
        assert "denied" in str(exc).lower()
    else:
        raise AssertionError("remote image was fetched")


def test_r14_docx_and_xlsx_use_house_colors() -> None:
    body = "See the [notes](https://example.com/notes).\n\n| Area | Status |\n|---|---|\n| Sign-in | Done |\n"
    docx = DocxRenderer().render(title="Report", body=body).files["document.docx"]
    from io import BytesIO

    from docx import Document
    from openpyxl import load_workbook

    document = Document(BytesIO(docx))
    xml = document.element.xml
    assert "0D5C75" in xml.upper()
    assert "F2F5F8" in xml.upper()
    assert str(document.styles["Heading 1"].font.color.rgb) == "111C26"
    sheet = XlsxRenderer().render(title="Report", body=body).files["document.xlsx"]
    book = load_workbook(BytesIO(sheet))
    grid = book[book.sheetnames[0]]
    assert grid.freeze_panes == "A2"
    assert grid["A1"].font.bold is True
    assert grid["A1"].fill.fgColor.rgb.endswith("F2F5F8")
    assert grid["B2"].data_type != "f"
