"""Parser-based HTML allowlist for standalone exports (nh3 / Ammonia + tinycss2).

Hosted preview and share responses set CSP `script-src 'none'` and a sandbox
that allows user-activated popups. Downloaded files do not, so the stored
bytes must be safe without those defenses.
"""

from __future__ import annotations

import re
from html import unescape

import nh3

from .css_sanitize import _has_breakout, sanitize_css, sanitize_inline_style
from .html_export import EXPORT_CSP_META, verify_export_document
from .svg_sanitize import SVG_CLEAN_CONTENT, SVG_TAGS, filter_svg_attribute, sanitize_svg_fragment, svg_allowed_attrs
from .svg_tree import remove_elements_with_content

MAX_HTML_BYTES = 2_000_000
SAFETY_CHANGE_ORDER = (
    "stripped_markup",
    "rewrote_image",
    "hardened_anchor",
    "escaped_title",
    "added_csp",
    "added_charset",
    "added_viewport",
    "added_doctype",
    "linkified_url",
    "added_heading",
    "normalized_document",
)


class HtmlSanitizeError(ValueError):
    """Unrecoverable HTML sanitizer failure (size, mutation, or missing policy)."""


# Document structure is rebuilt after fragment cleaning (Ammonia drops html/head/body).
_ALLOWED_TAGS: set[str] = {
    "a",
    "abbr",
    "address",
    "article",
    "aside",
    "b",
    "bdi",
    "bdo",
    "blockquote",
    "br",
    "caption",
    "cite",
    "code",
    "col",
    "colgroup",
    "dd",
    "del",
    "details",
    "dfn",
    "div",
    "dl",
    "dt",
    "em",
    "figcaption",
    "figure",
    "footer",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hr",
    "i",
    "img",
    "ins",
    "kbd",
    "li",
    "main",
    "mark",
    "nav",
    "ol",
    "p",
    "pre",
    "q",
    "rp",
    "rt",
    "ruby",
    "s",
    "samp",
    "section",
    "small",
    "span",
    "strong",
    "sub",
    "summary",
    "sup",
    "table",
    "tbody",
    "td",
    "tfoot",
    "th",
    "thead",
    "time",
    "tr",
    "u",
    "ul",
    "var",
    "video",
    "source",
    "wbr",
}

_CLEAN_CONTENT_TAGS: set[str] = {
    "script",
    "style",
    "iframe",
    "object",
    "embed",
    "math",
    "noscript",
    "template",
    "form",
    "input",
    "button",
    "textarea",
    "select",
    "option",
    "base",
    "link",
    "meta",
    "head",
    "html",
    "body",
    *SVG_CLEAN_CONTENT,
}

_ALLOWED_ATTRIBUTES: dict[str, set[str]] = {
    "*": {"class", "id", "title", "lang", "dir", "data-label", "aria-label"},
    "a": {"href", "title"},
    "img": {"alt", "width", "height", "src", "srcset"},
    "video": {"controls", "poster", "src", "preload", "playsinline", "muted", "loop", "width", "height"},
    "source": {"src", "type"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan", "scope"},
    "col": {"span"},
    "colgroup": {"span"},
    "ol": {"start", "type"},
    "time": {"datetime"},
    "blockquote": {"cite"},
    "q": {"cite"},
    "del": {"cite", "datetime"},
    "ins": {"cite", "datetime"},
}

for _tag in _ALLOWED_TAGS:
    _ALLOWED_ATTRIBUTES.setdefault(_tag, set()).add("style")
for _tag, _names in svg_allowed_attrs().items():
    _ALLOWED_ATTRIBUTES.setdefault(_tag, set()).update(_names)

_TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title>", re.I | re.S)
_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
_BODY_RE = re.compile(r"<body\b[^>]*>(.*?)</body>", re.I | re.S)
_VIEWPORT_META = '<meta name="viewport" content="width=device-width, initial-scale=1">'


class _MediaSkip:
    """Sentinel: this attribute is not a hosted video or poster attribute."""


_MEDIA_SKIP = _MediaSkip()
_ASSET_NAME = re.compile(r"ast_[a-z2-7]{12}\.(mp4|webm|png|jpg|webp)\Z")
_VIDEO_EXT = frozenset({"mp4", "webm"})
_POSTER_EXT = frozenset({"png", "jpg", "webp"})


def _media_attribute(tag: str, attr: str, value: str) -> str | None | _MediaSkip:
    """Hosted file names on video and source. ``_MEDIA_SKIP`` means this attribute is not one of those."""
    if tag not in ("video", "source"):
        return _MEDIA_SKIP
    cleaned = value.strip()
    if attr in ("src", "poster"):
        if _ASSET_NAME.fullmatch(cleaned) is None:
            return None
        ext = cleaned.rsplit(".", 1)[-1]
        if attr == "poster":
            return cleaned if ext in _POSTER_EXT else None
        return cleaned if ext in _VIDEO_EXT else None
    if tag == "source" and attr == "type":
        return cleaned if cleaned in ("video/mp4", "video/webm") else None
    if tag == "video" and attr == "preload":
        return cleaned if cleaned in ("none", "metadata", "auto") else None
    if tag == "video" and attr in ("width", "height"):
        return cleaned if cleaned.isdigit() else None
    return _MEDIA_SKIP


def _attribute_filter(tag: str, attr: str, value: str) -> str | None:
    """Allow public http(s) on <a href> only; reject other remote resource URLs."""
    if tag in SVG_TAGS:
        return filter_svg_attribute(tag, attr, value)
    if attr == "style":
        return sanitize_inline_style(value) or None
    # srcset is a candidate list, not one URL. A non-URL return here would keep
    # a remote or relative candidate on an otherwise valid img.
    if tag == "img" and attr == "srcset":
        return value.strip() if _img_attr_kept(attr, value) else None
    media = _media_attribute(tag, attr, value)
    if not isinstance(media, _MediaSkip):
        return media
    if attr not in ("href", "src", "cite", "xlink:href", "action", "formaction", "poster"):
        return value
    from .links import classify_href, emit_href, public_href_or_none

    kind = classify_href(value)
    if kind in ("fragment", "relative"):
        # Relative/fragment only — never protocol-relative (classify blocks those).
        # Emit minimally normalized original (do not percent-decode).
        return emit_href(value) or None
    if tag == "a" and attr == "href":
        # Public http(s), or intentional //host upgraded when the host is public.
        return public_href_or_none(value)
    if tag == "img" and attr == "src" and _img_attr_kept(attr, value):
        return value.strip()
    # img src, cite, and every other URL-bearing attribute stay local-only.
    return None


def _img_attr_kept(attr: str, value: str) -> bool:
    from .raster_data import img_attr_verdict

    return img_attr_verdict(attr, value) == "keep"


_IMG_TAG_RE = re.compile(r"<img\b([^>]*)/?>", re.I)


def _without_attr(tag: str, name: str) -> str:
    """Drop one quoted or bare attribute from a start tag."""
    return re.sub(
        rf"""\s+{re.escape(name)}\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""",
        "",
        tag,
        count=1,
        flags=re.I,
    )


def _attr(attrs: str, name: str) -> str | None:
    m = re.search(rf"""\b{name}\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""", attrs, re.I)
    if not m:
        return None
    return m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else m.group(4))


def rewrite_remote_images_to_links(html: str) -> str:
    """Turn remote ``<img src=https://…>`` into a clickable ``<a href>`` (nothing loads on open)."""
    from html import escape

    from .links import public_href_or_none

    def repl(m: re.Match[str]) -> str:
        attrs = m.group(1)
        src = _attr(attrs, "src") or ""
        srcset = _attr(attrs, "srcset") or ""
        kept_src = _img_attr_kept("src", src)
        kept_srcset = bool(srcset) and _img_attr_kept("srcset", srcset)
        if kept_src or (not src.strip() and kept_srcset):
            tag_html = m.group(0)
            if srcset and not kept_srcset:
                tag_html = _without_attr(tag_html, "srcset")
            return tag_html
        alt = (_attr(attrs, "alt") or "").strip() or "image"
        href = public_href_or_none(src)
        if not href:
            # Drop non-public remote images; keep a text label when alt was set.
            return escape(alt) if (_attr(attrs, "alt") or "").strip() else ""
        return (
            f'<a href="{escape(href, quote=True)}" rel="noopener noreferrer nofollow" target="_blank">{escape(alt)}</a>'
        )

    return _IMG_TAG_RE.sub(repl, html)


def _strip_titles_outside_svg(fragment: str) -> str:
    """Remove ``<title>`` elements that are not inside an ``<svg>`` root."""
    from .svg_tree import svg_root_spans

    spans = svg_root_spans(fragment)

    def inside(start: int, end: int) -> bool:
        return any(open_at <= start and end <= close_at for open_at, close_at in spans)

    parts: list[str] = []
    last = 0
    for match in _TITLE_RE.finditer(fragment):
        if inside(match.start(), match.end()):
            continue
        parts.append(fragment[last : match.start()])
        last = match.end()
    parts.append(fragment[last:])
    return "".join(parts)


def sanitize_html_document(body: str, *, linkify: bool = True, changes: list[str] | None = None) -> str:
    """Return a complete HTML document with allowlisted markup and sanitized CSS.

    Public http(s) ``<a href>`` links are kept (with rel/target hardening). Remote
    ``<img src>`` becomes a clickable link to the image URL. CSS ``url()``, fonts,
    and iframes stay self-contained — no remote subresource fetch on open.
    """
    if len(body.encode("utf-8")) > MAX_HTML_BYTES:
        raise HtmlSanitizeError("page too large")
    title_m = _TITLE_RE.search(body)
    submitted_title = title_m.group(1).strip() if title_m else ""
    raw_title = unescape(submitted_title).strip() if submitted_title else ""
    # clean_text encodes spaces as &#32;. Unescape once, then escape once, so a
    # space stays a space and markup is a single entity.
    cleaned_title = nh3.clean_text(raw_title).strip() if raw_title else ""
    from .links import _html_label

    title = _html_label(cleaned_title) if cleaned_title else ""
    # Do not unescape style contents before sanitizing (entity-encoded tags stay inert).
    css = sanitize_css("\n".join(_STYLE_RE.findall(body)))
    if _has_breakout(css):
        css = ""

    body_m = _BODY_RE.search(body)
    fragment = body_m.group(1) if body_m else body
    fragment = _STYLE_RE.sub("", fragment)
    # Drop document titles in the body. A ``<title>`` inside ``<svg>`` is the
    # tooltip for a truncated chart label and has to stay. ``title`` is not a
    # clean-content tag, or nh3 would delete those tooltips too.
    fragment = _strip_titles_outside_svg(fragment)
    # Before nh3 drops remote img src, rewrite public ones to anchors.
    imaged = rewrite_remote_images_to_links(fragment)
    if changes is not None and imaged != fragment:
        changes.append("rewrote_image")
    fragment = imaged
    # nh3 unwraps unknown SVG tags and can leak their children; drop active ones first.
    if "<svg" in fragment.lower():
        fragment = remove_elements_with_content(fragment, SVG_CLEAN_CONTENT)

    nh3_in = fragment
    cleaned = nh3.clean(
        fragment,
        tags=_ALLOWED_TAGS | set(SVG_TAGS),
        clean_content_tags=_CLEAN_CONTENT_TAGS,
        attributes={k: set(v) for k, v in _ALLOWED_ATTRIBUTES.items()},
        attribute_filter=_attribute_filter,
        url_schemes={"http", "https", "data"},
        link_rel="noopener noreferrer nofollow",
        strip_comments=True,
    )
    if changes is not None and cleaned != nh3_in:
        changes.append("stripped_markup")
    from .links import harden_external_anchors, linkify_html_text

    # Linkify bare public URLs in text nodes; harden rel/target on external <a href>.
    # Private-host URLs left as text fail check_content; attribute filter already
    # dropped them from href/src. Do not run strip_remote_urls here — it would
    # also erase allowed href values.
    cleaned = sanitize_svg_fragment(cleaned)
    if linkify:
        linked = linkify_html_text(cleaned)
        if changes is not None and linked != cleaned:
            changes.append("linkified_url")
        cleaned = linked
    hardened = harden_external_anchors(cleaned)
    if changes is not None and hardened != cleaned:
        changes.append("hardened_anchor")
    cleaned = hardened

    if changes is not None:
        # Compare to the submitted title text, not the unescaped copy. An
        # already-escaped title such as AT&amp;T matches after the round trip.
        if title and title != submitted_title:
            changes.append("escaped_title")
        lowered = body.lower()
        if "<!doctype html>" not in lowered:
            changes.append("added_doctype")
        if EXPORT_CSP_META not in body:
            changes.append("added_csp")
        if 'charset="utf-8"' not in lowered and "charset='utf-8'" not in lowered:
            changes.append("added_charset")
        if _VIEWPORT_META not in body:
            changes.append("added_viewport")
    style_block = f"<style>\n{css}\n</style>\n" if css.strip() else ""
    title_block = f"<title>{title}</title>\n" if title else ""
    doc = (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        f"{EXPORT_CSP_META}\n"
        '<meta charset="utf-8">\n'
        f"{_VIEWPORT_META}\n"
        f"{title_block}"
        f"{style_block}"
        "</head>\n"
        f"<body>\n{cleaned}\n</body>\n"
        "</html>\n"
    )
    # Final gate: style contents must not contain a markup breakout.
    for m in _STYLE_RE.finditer(doc):
        if _has_breakout(m.group(1)):
            doc = _STYLE_RE.sub("<style></style>\n", doc, count=1)
    try:
        verify_export_document(doc, _ALLOWED_TAGS)
    except ValueError as exc:
        raise HtmlSanitizeError(str(exc)) from exc
    if changes is not None:
        if doc != body and not changes:
            changes.append("normalized_document")
        changes[:] = [name for name in SAFETY_CHANGE_ORDER if name in changes]
    return doc
