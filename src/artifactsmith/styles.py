"""HTML visual-design presets. Writing, facts, links, and sanitizer stay unchanged."""

from __future__ import annotations

STYLES: tuple[str, ...] = ("house", "bold", "editorial", "playful", "terminal", "swiss")
ALLOWED_STYLES: frozenset[str] = frozenset(STYLES)
DEFAULT_STYLE = "house"
EMOJI_STYLES: frozenset[str] = frozenset()
STYLE_HELP = ", ".join(STYLES)

_QUALITY = (
    "- Works on iPhone width and on desktop. Keep body text readable: strong contrast and a "
    "comfortable line length (about 68ch). Use HTML tables for tabular data. Draw every visual "
    "with HTML and CSS only. Use the fonts named for that style. No scripts. No remote images as decoration."
)


class StyleError(ValueError):
    """Unknown style name."""


def parse_style(value: str | None, *, default: str = DEFAULT_STYLE) -> str:
    """Return a canonical style name, or raise StyleError listing the allowed values."""
    raw = default if value is None else str(value).strip()
    if raw == "":
        raw = default
    name = raw.lower()
    if name not in ALLOWED_STYLES:
        raise StyleError(f"style must be one of: {STYLE_HELP}")
    return name


# Each block replaces only the "Visual design:" section of the HTML system prompt.
VISUAL_BLOCKS: dict[str, str] = {
    "bold": f"""Visual design:
- White page and a huge white headline on a solid #12304a band. No gradient and no pill badges.
- Stat tiles are solid and distinct: blue #1d4f91, green #17693f, amber #8a4b00, red #a8201a,
  and slate #3a4a5c, each with white text. Radius is 6px. Code uses the same solid band.
- One deep teal accent. Body copy stays dark on white. No emoji and no window dots.
{_QUALITY}
""",
    "editorial": f"""Visual design:
- A magazine feature. Paper background, a very large Newsreader headline, one rule under the title,
  a drop cap on the opening paragraph, and a large italic pull quote. Two columns on desktop;
  one column on a phone.
- Ink with one deep red accent. No number before every heading, no rule above every heading,
  and no double rules. No emoji.
{_QUALITY}
""",
    "playful": f"""Visual design:
- Cream background and rounded cards in coral, sunflower, mint, sky, and lilac. Outlines are 2px.
  Radius is 8px. No shadow and no tilt. Public Sans for text.
- Badge text is ink on the surface color. Fun but readable. No emoji.
{_QUALITY}
""",
    "terminal": f"""Visual design:
- Dark background, Atkinson Hyperlegible Mono, and a cyan accent. No neon green and no grid.
- A dollar sign only on a real command line. Borders are 1px. No fake window bars and no emoji.
{_QUALITY}
""",
    "swiss": f"""Visual design:
- White background, a strict grid, and a huge Public Sans headline. One signal-red accent on numbers.
- One 2px rule under the title and 1px dividers between sections. No thick bars, no section index
  numbers, no shadows, no rounded corners, and no emoji.
{_QUALITY}
""",
}


def html_system_prompt(base: str, style: str) -> str:
    """Return the HTML system prompt with ``style``'s visual block swapped in.

    ``house`` is ``base`` unchanged. Other presets replace only the Visual design
    section. Every style keeps the writing-rule "No emoji."
    """
    name = parse_style(style)
    if name == DEFAULT_STYLE:
        return base
    text = base
    if name in EMOJI_STYLES:
        text = text.replace(" No emoji.", "")
    start = text.index("Visual design:\n")
    end = text.index("\nOtherwise respond in EXACTLY this format")
    return text[:start] + VISUAL_BLOCKS[name].rstrip() + "\n" + text[end:]
