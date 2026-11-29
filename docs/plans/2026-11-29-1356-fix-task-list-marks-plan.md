---
title: Task List Marks - Plan
type: fix
date: 2026-11-29
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
deepened: 2026-11-29
---

# Task List Marks - Plan

## Goal Capsule

- Objective: A reader of a published markdown page sees each task’s own checkbox, and an open parent stays open when a nested child is done.
- Means: Put back only a leading task mark on the normal serialize path (KTD1), and read each item’s checkbox from that item alone (KTD3).
- Authority: The 2026-11-29 repro on main `ac43ac7` and the security constraints outrank this plan.
- Stop: Stop if the fix needs a change to `escape_all_md_punctuation`, the HTML sanitizer, the secret scan, or the private-link checks.
- Execution: Cover the reported inputs with unit tests, then change the serializer and the parent check. One pull request against main. Do not merge.

## Product Contract

### Summary

Published task lists will keep a leading `[ ]`, `[x]`, or `[X]` so the page can draw the checkbox. A parent’s mark will follow its own brackets. Every other escape stays as strict as it is now.

### Problem Frame

On 2026-11-29, `publish` of a markdown task list stored the brackets escaped, so the share page showed the literal text `[ ] Parent task open`. The same round trip inserts a blank line into a tight nested task list, which makes it loose. `render_layout` already draws the mark and the screen-reader words when the source is unescaped. Separately, `parse_markdown("- [ ] Parent\n  - [x] Child\n")` reports the open parent as done.

### Requirements

#### Stored source

- R1. `publish` of markdown stores flat and nested list items whose text starts with `[ ]`, `[x]`, or `[X]` with that mark unescaped.
- R2. A tight nested task list does not gain a blank line between a parent item and its child list. A task list that already has that blank line stays loose.
- R4. A bracket that is not a task mark at the start of a list item stays escaped. The fail-closed punctuation escape still escapes a leading task mark. Links, images, and charts stay. The secret scan and the private-link checks stay as strict as they are.

#### Rendered page

- R3. The page built from that stored source shows the checkbox mark, with `Done` or `Not done` in the screen-reader text, for styles `house`, `bold`, `editorial`, `playful`, `terminal`, and `swiss`.
- R5. A parent’s checkbox depends only on that item’s own `[ ]`, `[x]`, or `[X]`. An unchecked parent with a checked child stays not done.

#### Proof

- R6. Unit tests cover R1 through R5, including a non-task bracket that stays escaped. `make ci` passes.
- R7. The pull request body lists what was tested and how. The pull request targets main and stays unmerged.

### Scope Boundaries

Out of scope: edits to the HTML sanitizer, the secret scan, private-link classification, chart rendering, image handling, and the glyph or screen-reader markup that already works on unescaped source. No file splits and no other serializer cleanup.

#### Deferred to Follow-Up Work

- Making every nested list tight, including lists that are not task lists. Today’s non-task round trip stays byte-for-byte.

### Acceptance Examples

- AE1. Publish markdown `# Flat tasks\n\n- [ ] open item\n- [x] done item\n`. The stored document contains `- [ ] open item` and `- [x] done item`. Covers R1.
- AE2. Publish a tight list `- [ ] Parent\n  - [x] Child\n`. The stored document has no blank line between those two items, and both marks are unescaped. The page’s parent is not done and the child is done. Covers R2, R3, R5.
- AE3. An item `- [ ] see [note]` stores the leading `[ ]` unescaped and stores `[note]` escaped. Covers R4.

### Sources

- `src/artifactsmith/renderers/md_sanitize.py` parses with CommonMark and linkify. It does not enable the task-list plugin. `sanitize_markdown` then calls `serialize_blocks`.
- `src/artifactsmith/renderers/md_serialize.py` `escape_md_text` escapes `[` and `]`. A paragraph is written with a trailing blank line, so a paragraph plus a nested list becomes a loose item.
- `src/artifactsmith/renderers/safety.py` `sanitize_text` is what `render_checked_body` runs for non-HTML publish.
- `src/artifactsmith/layout/parse.py` enables task lists when the source contains `[ ]`, `[x]`, or `[X]`. `_item_checked` walks tokens until `list_item_close`, which includes a nested item. The checkbox lives on an inline child.
- `src/artifactsmith/styles.py` names the six styles in R3.

## Planning Contract

### Key Technical Decisions

- KTD1. Inside list serialization, after text escaping, put back a task mark only when the item’s first line began as `[ ]`, `[x]`, or `[X]` followed by U+0020, U+0009, or the end of the line. `serialize_blocks` has one production caller, `sanitize_markdown`, and that function already runs the destination policy check on the serialized string, so the check sees the restored marks. If the check fails, store only `escape_all_md_punctuation` of that string and do not restore again. Leave `escape_md_text` and `escape_all_md_punctuation` unchanged. Enabling the task-list plugin on the sanitizer parser loses: that parser is shared with spreadsheet cells, the plugin emits an HTML checkbox, and the layout path will not read that HTML back as a task mark. A default-off flag on the serializer also loses, because a restore after the policy check would store bytes the check never saw. Governs R1, R4.
- KTD2. When a tight list item’s first line is a task mark, drop only the blank line between that hidden paragraph and its nested list. Do not join the task line to the next line. Detect tightness from the paragraph token the parser already marks hidden. Leave a loose task list, and every non-task list, on the current spacing. Governs R2.
- KTD3. Decide `_item_checked` from the checkbox token that belongs to that item. Stop before a nested list. Do not change the glyph or the `Done` / `Not done` spans. Governs R3, R5.

### High-Level Technical Design

```mermaid
flowchart TD
  src[Published markdown] --> parse[CommonMark parse without task lists]
  parse --> esc[Escape text specials]
  esc --> mark[Restore a leading task mark on each item]
  mark --> tight[Drop an inserted blank line in a tight task item]
  tight --> policy{Destinations policy-clean?}
  policy -->|no| closed[Escape all punctuation, including the marks]
  policy -->|yes| store[Store the restored markdown]
  closed --> store
  store --> layout[Layout parse with task lists]
  layout --> own[Checkbox from this item only]
```

### Assumptions

- The installed markdown-it parser sets `hidden` on a paragraph that belongs to a tight list. KTD2 uses that flag.
- The serializer already rewrites `*` and `+` bullets as `-`. KTD1 applies to the bullet the serializer already emits, including an ordered item.
- A second sanitize of the restored document matches the first result.
- Uppercase `[X]` is a checked mark, same as `[x]`.

### Risks & Dependencies

- The restored string is the string the destination policy check accepts. A restore after that check could store a link the check never saw. KTD1 keeps the check on the serialized result.
- `[x]` and `[X]` are legal link labels. A search that unescapes every `\[x\]`, or that treats a non-breaking space as the gap after the mark, can glue a destination back on. KTD1 limits the match to the item’s first line and to U+0020, U+0009, or end of line.
- KTD2 must not delete the newline after the mark. Joining `[x]` to a following `(http://127.0.0.1)` would build a link.

### Sequencing

U1 and U2 are independent. Land them on one branch.

## Implementation Units

### U1. Keep leading task marks

**Goal:** Stored markdown keeps a leading task mark and does not loosen a tight nested task list.

**Requirements:** R1, R2, R4, R6

**Dependencies:** none

**Files:** `src/artifactsmith/renderers/md_serialize.py`, `tests/unit/test_task_marks.py`

**Approach:** Apply KTD1 and KTD2 in the list serializer. Do not edit the escape helpers. Do not add a second restore after the destination policy check.

**Execution note:** Add the failing cases from AE1, AE3, and the stored-source half of AE2 (unescaped marks, no inserted blank line) before changing the serializer.

**Patterns to follow:** `escape_md_text` for the characters that stay escaped. The keep-corpus tests for a second sanitize that matches the first.

**Test scenarios:**

- Happy path: `sanitize_markdown` of the AE1 source returns `- [ ] open item` and `- [x] done item` with no backslash before those brackets.
- Happy path: the same function on `- [X] done` returns `- [X] done`.
- Happy path: the AE2 source returns both marks unescaped and has no blank line between `Parent` and the child item.
- Edge: `- [ ]` and `- [x]` with no words after the mark stay unescaped.
- Edge: `- [x]tra` is not a task mark, so the brackets stay escaped.
- Edge: a loose task list that already has a blank line between parent and child still has that blank line.
- Edge: a tight nested list that is not a task list keeps its current serialized bytes.
- Integration: sanitizing the AE1 result a second time returns the same string.
- Security: `- [ ] see [note]` keeps the leading mark and escapes `[note]`. A public link on the same item stays that link.
- Security: `- [x](javascript:alert(1))` and `- [x](http://127.0.0.1/)` do not store a link destination to that target.
- Security: `- [ ] see http://127.0.0.1/secret` does not become a markdown link to that host, and the private-link check still reports the host when the text remains. A secret on a task item is still reported.
- Security: a document the sanitizer already fail-closes, with a task item in it, stores the task brackets escaped, and a second sanitize matches the first.
- Edge: a mark followed by U+00A0 is not restored. A task line that is only `[x]`, with `(http://127.0.0.1)` on the next line, stays two lines and is not a link.

**Verification:** The new tests pass, and a non-task bracket in an item is still escaped.

### U2. Parent mark follows its own checkbox

**Goal:** An open parent stays not done when a child is done.

**Requirements:** R3, R5, R6

**Dependencies:** none

**Files:** `src/artifactsmith/layout/parse.py`, `tests/unit/test_task_marks.py`

**Approach:** Apply KTD3 inside `_item_checked`. Leave the span markup in `_item` as it is.

**Execution note:** Add the nested parent/child cases before changing the walk.

**Patterns to follow:** The existing fast-mode task test in `tests/unit/test_layout.py`, which already expects the glyph and the visually hidden words for a flat list.

**Test scenarios:**

- Happy path: `parse_markdown("- [ ] Parent\n  - [x] Child\n")` renders the parent with `Not done` and the child with `Done`.
- Happy path: `- [x] Parent\n  - [ ] Child\n` renders the parent with `Done` and the child with `Not done`.
- Happy path: a child `[X]` does not mark an open parent done, and a flat `[X]` item is done.
- Edge: a flat `- [ ] alone` stays not done, and a following sibling `- [x] next` does not change the earlier item.
- Integration: `render_layout` on the AE2 source, for each of the six styles, includes the checkbox glyph and the screen-reader words for both items.

**Verification:** The parent’s screen-reader word matches its own brackets in every case above.

## Verification Contract

- `make ci` from the repo root, which runs lint, typecheck, tests, and the denylist.
- The new module `tests/unit/test_task_marks.py` is part of that pytest run.
- Existing link, image, chart, secret, and private-link tests stay in the suite and must still pass. U1 adds the cases that run on the string `sanitize_markdown` returns, including a fail-closed document and a private host beside a task mark.

## Definition of Done

- R1 through R7 hold.
- U1 and U2 are complete by their own verification lines.
- The diff has no unused helper from a discarded approach.
- One pull request is open against main, and it is not merged.
