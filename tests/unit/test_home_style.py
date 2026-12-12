"""Style rules for the public landing page."""

from __future__ import annotations

import re
from pathlib import Path

import tinycss2

from artifactsmith.fonts import ATKINSON, FONTS, PUBLIC_SANS
from artifactsmith.web.trial_pages import _HOME_CSP

ROOT = Path(__file__).resolve().parents[2]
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
_LEFT = frozenset(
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


def _px(value: str) -> list[float]:
    found = [float(item) for item in re.findall(r"(-?\d*\.?\d+)px", value)]
    if not found and value.strip() in {"0", "none"}:
        return [0.0]
    return found


def _decls(css: str) -> list[tinycss2.ast.Declaration]:
    nodes = tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True)
    found: list[tinycss2.ast.Declaration] = []
    pending = list(nodes)
    while pending:
        node = pending.pop(0)
        if node.type == "qualified-rule":
            found.extend(
                item
                for item in tinycss2.parse_declaration_list(node.content, skip_whitespace=True)
                if item.type == "declaration"
            )
        elif node.type == "at-rule" and node.content is not None:
            pending.extend(tinycss2.parse_rule_list(node.content, skip_comments=True, skip_whitespace=True))
    return found


def _check_left(decl: tinycss2.ast.Declaration) -> None:
    if decl.name not in _LEFT:
        return
    value = tinycss2.serialize(decl.value).strip()
    widths = _px(value)
    assert widths, (decl.name, value)
    assert max(widths) <= 2, (decl.name, value)


def test_home_page_follows_style_rules() -> None:
    """No gradients, banned fonts, backdrop-filter, or a left border over 2px."""
    html = (ROOT / "src/artifactsmith/web/static/home.html").read_text(encoding="utf-8")
    assert f'content="{_HOME_CSP}"' in html
    compact = re.sub(r"\s+", "", html).lower()
    assert "gradient(" not in compact
    assert "backdrop-filter" not in compact
    for name in _BANNED:
        assert re.search(rf"\b{re.escape(name)}\b", html, re.I) is None
    blocks = re.findall(r"<style>(.*?)</style>", html, flags=re.S)
    assert blocks
    for block in blocks:
        for decl in _decls(block):
            _check_left(decl)
    for inline in re.findall(r'style="([^"]*)"', html):
        for decl in tinycss2.parse_declaration_list(inline, skip_comments=True, skip_whitespace=True):
            if decl.type == "declaration":
                _check_left(decl)
    assert html.count("font-display:swap") == 3
    assert 'rel="preload" as="font" type="font/woff2"' in html
    for item in FONTS:
        if item.family in {PUBLIC_SANS, ATKINSON}:
            assert f"/s/_fonts-assets/{item.served}" in html
    assert "--accent:#0d5c75" in compact
    assert "--ink:#111c26" in compact
