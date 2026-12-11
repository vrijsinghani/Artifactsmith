"""Translate a Mermaid fence into a flow or sequence model.

The drawer is unchanged. A diagram this module does not understand returns
None so the page keeps the fence as code and exports keep their table.
"""

from __future__ import annotations

import re
from html import unescape

from .diagram_parse import Flow, FlowEdge, FlowNode, Sequence, Step

_MAX_NODES = 24
_MAX_EDGES = 48
_MAX_ACTORS = 8
_MAX_STEPS = 40
_MAX_LABEL = 200
_MAX_CHARS = 20_000
_MAX_LINE = 4_000
_MAX_TOKENS = 200

_FLOW_HEAD = re.compile(r"^(?:flowchart|graph)(?:\s+(TD|TB|BT|LR|RL))?\b", re.I)
_SEQ_HEAD = re.compile(r"^sequenceDiagram\b", re.I)
_DIR = {"TD": "TB", "TB": "TB", "BT": "TB", "LR": "LR", "RL": "LR"}
_SKIP = frozenset({"style", "classdef", "class", "linkstyle", "click"})
_BR = re.compile(r"<br\s*/?>", re.I)
_PART = re.compile(r"^(?:participant|actor)\s+(\S+?)(?:\s+as\s+(.+))?$", re.I)
_NOTE = re.compile(r"^note\s+(?:over|(?:left|right)\s+of)\s+([^:]+):\s*(.*)$", re.I)
_DIV = re.compile(r"^(?:loop|alt|else|opt|par)(?:\s+.*)?$", re.I)
_DIR_LINE = re.compile(r"^direction\s+(TD|TB|BT|LR|RL)\b", re.I)
_IDENT = re.compile(r"[A-Za-z0-9_]+")
_ARROWS: tuple[tuple[str, bool], ...] = (
    ("-->>", True),
    ("-->", True),
    ("--)", True),
    ("--x", True),
    ("->>", False),
    ("->", False),
    ("-x", False),
    ("-)", False),
)


class _Over(Exception):
    """A node, edge, actor, or step passed the existing cap."""


def parse(content: str) -> Flow | Sequence | None:
    """A flow or sequence, or None when the fence should stay as it is today."""
    text = content or ""
    if len(text) > _MAX_CHARS:
        return None
    lines = _logical_lines(text)
    if any(len(line) > _MAX_LINE for line in lines):
        return None
    found = _header(lines)
    if found is None:
        return None
    kind, direction, index, trailing = found
    try:
        if kind == "sequence":
            return _sequence(lines, index, trailing)
        return _flow(lines, index, direction, trailing)
    except _Over:
        return None


def _header(lines: list[str]) -> tuple[str, str, int, str] | None:
    for index, raw in enumerate(lines):
        text = _strip_comment(raw).strip()
        if not text or text.startswith("%%"):
            continue
        flow = _FLOW_HEAD.match(text)
        if flow:
            word = (flow.group(1) or "TD").upper()
            return "flow", _DIR[word], index, text[flow.end() :].strip()
        seq = _SEQ_HEAD.match(text)
        if seq:
            return "sequence", "", index, text[seq.end() :].strip()
        return None
    return None


def _flow(lines: list[str], start: int, direction: str, trailing: str) -> Flow | None:
    built = _FlowBuild(direction)
    if trailing:
        built.statement(trailing)
    depth = 0
    for raw in lines[start + 1 :]:
        text = _strip_comment(raw).strip()
        if not text or text.startswith("%%"):
            continue
        word = text.split(None, 1)[0].lower()
        if word == "subgraph":
            depth += 1
            continue
        if word == "end":
            if depth:
                depth -= 1
            continue
        if word == "direction":
            if depth == 0:
                match = _DIR_LINE.match(text)
                if match:
                    built.direction = _DIR[match.group(1).upper()]
            continue
        if word in _SKIP:
            continue
        for statement in _statements(text):
            built.statement(statement)
    if not built.edges:
        return None
    return Flow(built.direction, built.order, built.edges, 0)


class _FlowBuild:
    def __init__(self, direction: str) -> None:
        self.direction = direction
        self.nodes: dict[str, FlowNode] = {}
        self.order: list[FlowNode] = []
        self.names: set[str] = set()
        self.edges: list[FlowEdge] = []
        self.bare: dict[str, bool] = {}

    def statement(self, line: str) -> None:
        tokens = _flow_tokens(line)
        if not tokens:
            return
        groups: list[list[tuple[str, str, str]]] = []
        current: list[tuple[str, str, str]] = []
        hops: list[tuple[bool, str]] = []
        prev = ""
        for token in tokens:
            if token == "&":
                if prev != "node":
                    return
                prev = "&"
                continue
            kind = token[0]
            if kind == "node":
                if prev == "node":
                    return
                current.append((str(token[1]), str(token[2]), str(token[3])))
                prev = "node"
                continue
            if prev != "node":
                return
            groups.append(current)
            current = []
            hops.append((bool(token[1]), str(token[2])))
            prev = "edge"
        if prev in {"&", "edge"} or not current:
            return
        groups.append(current)
        if hops and len(groups) != len(hops) + 1:
            return
        idents = [item for group in groups for item in group]
        for ident, label, shape in idents:
            self._node(ident, label, shape)
        for index, (dashed, label) in enumerate(hops):
            for src, _label, _shape in groups[index]:
                for dst, _label2, _shape2 in groups[index + 1]:
                    self._edge(src, dst, label, dashed)

    def _node(self, ident: str, label: str, shape: str) -> str:
        shown = _clip(label or ident)
        explicit = shown != ident or shape != "box"
        found = self.nodes.get(ident)
        if found is not None:
            if self.bare.get(ident) and explicit:
                self._rename(ident, found, shown, shape)
            return found.name
        name = self._fresh(shown)
        if len(self.order) >= _MAX_NODES:
            raise _Over()
        node = FlowNode(name, shape, False)
        self.names.add(name)
        self.nodes[ident] = node
        self.bare[ident] = not explicit
        self.order.append(node)
        return name

    def _rename(self, ident: str, found: FlowNode, shown: str, shape: str) -> None:
        old = found.name
        self.names.discard(old)
        name = self._fresh(shown)
        self.names.add(name)
        found.name = name
        found.shape = shape
        self.bare[ident] = False
        if name == old:
            return
        for edge in self.edges:
            if edge.src == old:
                edge.src = name
            if edge.dst == old:
                edge.dst = name

    def _fresh(self, shown: str) -> str:
        name = shown
        while name in self.names:
            name += "\u200b"
        return name

    def _edge(self, src: str, dst: str, label: str, dashed: bool) -> None:
        if len(self.edges) >= _MAX_EDGES:
            raise _Over()
        if src not in self.nodes or dst not in self.nodes:
            return
        self.edges.append(FlowEdge(self.nodes[src].name, self.nodes[dst].name, _clip(label), dashed))


def _sequence(lines: list[str], start: int, trailing: str) -> Sequence | None:
    built = _SeqBuild()
    body = lines[start + 1 :]
    if trailing:
        body = [trailing, *body]
    for raw in body:
        text = _strip_comment(raw).strip()
        if not text or text.startswith("%%"):
            continue
        built.line(text)
    if not built.actors or not any(step.kind == "msg" for step in built.steps):
        return None
    return Sequence(built.actors, built.steps, built.numbered, 0)


class _SeqBuild:
    def __init__(self) -> None:
        self.actors: list[str] = []
        self.steps: list[Step] = []
        self.numbered = False
        self.alias: dict[str, str] = {}
        self.names: set[str] = set()

    def line(self, text: str) -> None:
        low = text.lower()
        if low == "end" or low.startswith("activate ") or low.startswith("deactivate "):
            return
        if low == "autonumber" or low.startswith("autonumber "):
            self.numbered = True
            return
        part = _PART.match(text)
        if part:
            self._actor(part.group(1), part.group(2))
            return
        note = _NOTE.match(text)
        if note:
            names = [self._actor(piece.strip()) for piece in re.split(r"[,，]", note.group(1)) if piece.strip()]
            if names:
                self._step(Step("note", label=self._fit(note.group(2)), over=tuple(names)))
            return
        if _DIV.match(text):
            self._step(Step("divider", label=self._fit(text)))
            return
        found = _message(text)
        if found is None:
            return
        src, dst, label, dashed = found
        self._step(Step("msg", self._actor(src), self._actor(dst), self._fit(label), dashed))

    def _actor(self, ident: str, label: str | None = None) -> str:
        key = ident.strip()
        found = self.alias.get(key)
        if found is not None:
            return found
        shown = _clip(_label(label) if label is not None else _label(key))
        if not shown:
            raise _Over()
        name = shown
        while name in self.names:
            name += "\u200b"
        if len(self.actors) >= _MAX_ACTORS:
            raise _Over()
        self.names.add(name)
        self.alias[key] = name
        self.actors.append(name)
        return name

    def _step(self, step: Step) -> None:
        if len(self.steps) >= _MAX_STEPS:
            raise _Over()
        self.steps.append(step)

    def _fit(self, raw: str) -> str:
        return _clip(_label(raw))


def _message(text: str) -> tuple[str, str, str, bool] | None:
    best_at = -1
    best = ""
    dashed = False
    for arrow, is_dashed in _ARROWS:
        at = text.find(arrow)
        if at < 0:
            continue
        if best_at < 0 or at < best_at or (at == best_at and len(arrow) > len(best)):
            best_at = at
            best = arrow
            dashed = is_dashed
    if best_at < 0:
        return None
    src = _activation(text[:best_at].strip())
    rest = text[best_at + len(best) :].strip()
    if rest[:1] in "+-":
        rest = rest[1:].strip()
    if ":" in rest:
        dst_raw, _, label = rest.partition(":")
    else:
        dst_raw, label = rest, ""
    dst = _activation(dst_raw.strip())
    if not src or not dst:
        return None
    return src, dst, label.strip(), dashed


def _activation(token: str) -> str:
    text = token.strip()
    if len(text) > 1 and text[-1] in "+-":
        text = text[:-1].strip()
    return text


def _flow_tokens(line: str) -> list[tuple[str, str | bool, str, str] | str]:
    tokens: list[tuple[str, str | bool, str, str] | str] = []
    i = 0
    size = len(line)
    while i < size:
        while i < size and line[i].isspace():
            i += 1
        if i >= size:
            break
        if line[i] == "&":
            if not _push(tokens, "&"):
                return []
            i += 1
            continue
        if line[i] in "-=":
            arrow = _flow_arrow(line, i)
            if arrow is None:
                return []
            dashed, label, i = arrow
            if not _push(tokens, ("edge", dashed, label, "")):
                return []
            continue
        node = _flow_node(line, i)
        if node is None:
            return []
        ident, label, shape, i = node
        if not _push(tokens, ("node", ident, label, shape)):
            return []
    return tokens


def _push(tokens: list[tuple[str, str | bool, str, str] | str], item: tuple[str, str | bool, str, str] | str) -> bool:
    tokens.append(item)
    return len(tokens) <= _MAX_TOKENS


def _flow_arrow(line: str, i: int) -> tuple[bool, str, int] | None:
    if line.startswith("-.->", i):
        label, nxt = _bar_label(line, i + 4)
        return True, label, nxt
    if line.startswith("-.", i):
        end = line.find(".->", i + 2)
        if end < 0:
            return None
        label = _label(line[i + 2 : end])
        extra, nxt = _bar_label(line, end + 3)
        return True, extra or label, nxt
    if line.startswith("==>", i):
        label, nxt = _bar_label(line, i + 3)
        return False, label, nxt
    if line.startswith("==", i):
        end = line.find("==>", i + 2)
        if end < 0:
            return None
        return False, _label(line[i + 2 : end]), end + 3
    if line.startswith("-->", i):
        label, nxt = _bar_label(line, i + 3)
        return False, label, nxt
    if line.startswith("---", i):
        label, nxt = _bar_label(line, i + 3)
        return False, label, nxt
    if line.startswith("--", i):
        end = line.find("-->", i + 2)
        if end < 0:
            return None
        return False, _label(line[i + 2 : end]), end + 3
    return None


def _bar_label(line: str, i: int) -> tuple[str, int]:
    while i < len(line) and line[i].isspace():
        i += 1
    if i >= len(line) or line[i] != "|":
        return "", i
    quote = ""
    j = i + 1
    while j < len(line):
        ch = line[j]
        if quote:
            if ch == quote:
                quote = ""
            j += 1
            continue
        if ch == '"':
            quote = ch
            j += 1
            continue
        if ch == "|":
            return _label(line[i + 1 : j]), j + 1
        j += 1
    return "", i


def _flow_node(line: str, i: int) -> tuple[str, str, str, int] | None:
    match = _IDENT.match(line, i)
    if match is None:
        return None
    ident = match.group(0)
    j = i + len(ident)
    shape = "box"
    label = ident
    if j < len(line) and line[j] in "([{":
        parsed = _shape(line, j)
        if parsed is None:
            return None
        shape, label, j = parsed
        if not label:
            label = ident
    if line.startswith(":::", j):
        k = j + 3
        while k < len(line) and (line[k].isalnum() or line[k] in "_-"):
            k += 1
        j = k
    return ident, label, shape, j


def _shape(line: str, i: int) -> tuple[str, str, int] | None:
    if line.startswith("((", i):
        inner = _until(line, i + 2, "))")
        if inner is None:
            return None
        return "pill", _label(inner[0]), inner[1]
    if line.startswith("([", i):
        inner = _until(line, i + 2, "])")
        if inner is None:
            return None
        return "pill", _label(inner[0]), inner[1]
    if line.startswith("[(", i):
        inner = _until(line, i + 2, ")]")
        if inner is None:
            return None
        return "box", _label(inner[0]), inner[1]
    if line.startswith(("(", "[", "{"), i):
        inner = _bracket(line, i)
        if inner is None:
            return None
        kind = {"(": "pill", "[": "box", "{": "diamond"}[line[i]]
        return kind, _label(inner[0]), inner[1]
    return None


def _until(line: str, i: int, closer: str) -> tuple[str, int] | None:
    quote = ""
    j = i
    while j < len(line):
        ch = line[j]
        if quote:
            if ch == quote:
                quote = ""
            j += 1
            continue
        if ch == '"':
            quote = ch
            j += 1
            continue
        if line.startswith(closer, j):
            return line[i:j], j + len(closer)
        j += 1
    return None


def _bracket(line: str, i: int) -> tuple[str, int] | None:
    opener = line[i]
    closer = {"(": ")", "[": "]", "{": "}"}[opener]
    depth = 1
    quote = ""
    j = i + 1
    while j < len(line):
        ch = line[j]
        if quote:
            if ch == quote:
                quote = ""
            j += 1
            continue
        if ch == '"':
            quote = ch
            j += 1
            continue
        if ch == opener:
            depth += 1
        elif ch == closer:
            depth -= 1
            if depth == 0:
                return line[i + 1 : j], j + 1
        j += 1
    return None


def _clip(text: str) -> str:
    if len(text) <= _MAX_LABEL:
        return text
    return text[: _MAX_LABEL - 1].rstrip() + "…"


def _label(raw: str) -> str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1]
    text = _BR.sub(" ", text)
    text = unescape(text)
    return " ".join(text.split())


def _logical_lines(content: str) -> list[str]:
    """Join a hard-wrapped line that is still inside a quote or a bracket."""
    lines: list[str] = []
    buf: list[str] = []
    depth = 0
    quote = False
    for ch in content:
        if ch == "\r":
            continue
        if ch == "\n":
            if depth or quote:
                if not buf or buf[-1] != " ":
                    buf.append(" ")
                continue
            lines.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
        if quote:
            if ch == '"':
                quote = False
            continue
        if ch == '"':
            quote = True
        elif ch in "([{":
            depth += 1
        elif ch in ")]}" and depth:
            depth -= 1
    if buf:
        lines.append("".join(buf))
    return lines


def _strip_comment(line: str) -> str:
    depth = 0
    quote = False
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == '"':
                quote = False
            i += 1
            continue
        if ch == '"':
            quote = True
        elif ch in "([{":
            depth += 1
        elif ch in ")]}" and depth:
            depth -= 1
        elif ch == "%" and i + 1 < len(line) and line[i + 1] == "%" and depth == 0:
            return line[:i]
        i += 1
    return line


def _statements(line: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    quote = False
    for ch in line:
        if quote:
            buf.append(ch)
            if ch == '"':
                quote = False
            continue
        if ch == '"':
            quote = True
            buf.append(ch)
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}" and depth:
            depth -= 1
        if ch == ";" and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts
