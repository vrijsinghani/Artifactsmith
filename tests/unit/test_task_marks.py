"""Task marks survive publish, and a parent checkbox ignores its children."""

from __future__ import annotations

import pytest

from artifactsmith.layout.parse import parse_markdown
from artifactsmith.layout.render import render_layout
from artifactsmith.renderers.md_sanitize import sanitize_markdown
from artifactsmith.renderers.md_serialize import escape_all_md_punctuation
from artifactsmith.renderers.safety import check_content
from artifactsmith.styles import STYLES

_FLAT = "# Flat tasks\n\n- [ ] open item\n- [x] done item\n"
_TIGHT = "- [ ] Parent\n  - [x] Child\n"
_LOOSE = "- [ ] Parent\n\n  - [x] Child\n"
_NON_TASK = "- Parent\n  - Child\n"


def test_flat_task_marks_stay_unescaped():
    out = sanitize_markdown(_FLAT)
    assert "- [ ] open item" in out
    assert "- [x] done item" in out
    assert r"\[" not in out


def test_uppercase_checked_mark_stays_unescaped():
    assert sanitize_markdown("- [X] done\n") == "- [X] done\n"


def test_tight_nested_task_list_keeps_marks_and_stays_tight():
    out = sanitize_markdown(_TIGHT)
    assert out == "- [ ] Parent\n  - [x] Child\n"


def test_bare_task_marks_stay_unescaped():
    assert sanitize_markdown("- [ ]\n- [x]\n") == "- [ ]\n- [x]\n"


def test_mark_without_a_gap_stays_escaped():
    assert sanitize_markdown("- [x]tra\n") == "- \\[x\\]tra\n"


def test_loose_task_list_keeps_its_blank_line():
    out = sanitize_markdown(_LOOSE)
    assert out == "- [ ] Parent\n\n  - [x] Child\n"


def test_non_task_nested_list_keeps_today_spacing():
    assert sanitize_markdown(_NON_TASK) == "- Parent\n\n  - Child\n"


def test_sanitized_task_list_is_stable():
    once = sanitize_markdown(_FLAT)
    assert sanitize_markdown(once) == once


def test_only_a_leading_task_mark_is_unescaped():
    out = sanitize_markdown("- [ ] see [note]\n")
    assert out.startswith("- [ ] see ")
    assert r"\[note\]" in out


def test_public_link_on_a_task_item_stays_a_link():
    out = sanitize_markdown("- [ ] see [docs](https://example.com/docs)\n")
    assert out.startswith("- [ ] see ")
    assert "[docs](https://example.com/docs)" in out


def test_glued_destination_is_not_a_task_link():
    for raw in ("- [x](javascript:alert(1))\n", "- [x](http://127.0.0.1/)\n"):
        out = sanitize_markdown(raw)
        assert "javascript:" not in out
        assert "127.0.0.1" not in out
        assert "](" not in out


def test_private_url_beside_a_task_is_not_a_markdown_link():
    raw = "- [ ] see http://127.0.0.1/secret\n"
    out = sanitize_markdown(raw)
    assert "](http://127.0.0.1" not in out
    problems = check_content(out, fmt="markdown")
    assert any("127.0.0.1" in problem for problem in problems)


def test_secret_beside_a_task_is_still_reported():
    raw = "- [ ] token sk-" + ("a" * 24) + "\n"
    out = sanitize_markdown(raw)
    problems = check_content(out, fmt="markdown")
    assert any("possible secret" in problem for problem in problems)


def test_nbsp_after_a_mark_is_not_restored():
    out = sanitize_markdown("- [x]\u00a0(http://127.0.0.1/)\n")
    assert out.startswith("- \\[x\\]")
    assert "](http://127.0.0.1" not in out


def test_task_line_is_not_joined_to_the_next_line():
    out = sanitize_markdown("- [x]\n  (http://127.0.0.1)\n")
    assert out.splitlines()[0] == "- [x]"
    assert "](http://127.0.0.1" not in out
    assert len(out.splitlines()) >= 2


def test_ordered_task_mark_stays_unescaped():
    assert sanitize_markdown("1. [x] done\n") == "1. [x] done\n"


def test_fail_closed_escape_still_escapes_a_task_mark():
    once = escape_all_md_punctuation("- [ ] item\n")
    assert r"\[" in once
    assert escape_all_md_punctuation(once) == once


def _words(html: str) -> list[str]:
    return [part for part in html.split('class="asl-sr">')[1:] for part in [part.split("<", 1)[0]]]


def test_unchecked_parent_stays_open_when_child_is_done():
    blocks, _notes = parse_markdown(_TIGHT)
    html = blocks[0].children[0].html
    child = blocks[0].children[0].children[1].children[0].html
    assert "Not done" in html
    assert "Done" in child
    assert "\u2610" in html
    assert "\u2611" in child


def test_checked_parent_stays_done_when_child_is_open():
    blocks, _notes = parse_markdown("- [x] Parent\n  - [ ] Child\n")
    parent = blocks[0].children[0].html
    child = blocks[0].children[0].children[1].children[0].html
    assert "Done" in parent
    assert "Not done" in child


def test_uppercase_child_does_not_check_the_parent():
    blocks, _notes = parse_markdown("- [ ] Parent\n  - [X] Child\n")
    parent = blocks[0].children[0].html
    child = blocks[0].children[0].children[1].children[0].html
    assert "Not done" in parent
    assert "Done" in child


def test_flat_uppercase_item_is_done():
    blocks, _notes = parse_markdown("- [X] done\n")
    assert "Done" in blocks[0].children[0].html


def test_wrapped_checked_item_stays_done():
    blocks, _notes = parse_markdown("- [x]\n  Ship the build\n")
    assert "Done" in blocks[0].children[0].html
    assert "Ship the build" in blocks[0].children[0].plain


def test_bullet_link_is_not_rewritten_into_a_task():
    blocks, _notes = parse_markdown("- [x](https://example.com)\n")
    html = blocks[0].children[0].html
    assert 'href="https://example.com"' in html
    assert "asl-sr" not in html


def test_mark_glued_to_a_word_is_not_a_checkbox():
    blocks, _notes = parse_markdown("- [x]tra\n")
    html = blocks[0].children[0].html
    assert "asl-sr" not in html
    assert "[x]tra" in blocks[0].children[0].plain


def test_tab_after_a_checked_mark_stays_done():
    blocks, _notes = parse_markdown("- [x]\tdone\n")
    assert "Done" in blocks[0].children[0].html
    assert "done" in blocks[0].children[0].plain


def test_stored_markdown_keeps_a_wrapped_mark():
    out = sanitize_markdown("- [x]\n  Ship the build\n")
    assert out.splitlines()[0] == "- [x]"
    assert "Ship the build" in out


def test_a_later_sibling_does_not_change_an_open_item():
    blocks, _notes = parse_markdown("- [ ] alone\n- [x] next\n")
    assert "Not done" in blocks[0].children[0].html
    assert "Done" in blocks[0].children[1].html


@pytest.mark.parametrize("style", STYLES)
def test_page_shows_marks_and_screen_reader_words(style: str):
    html, _notes = render_layout(_TIGHT, style=style, title="Tasks")
    words = _words(html)
    assert words[0] == "Not done"
    assert "Done" in words
    assert "\u2610" in html
    assert "\u2611" in html
