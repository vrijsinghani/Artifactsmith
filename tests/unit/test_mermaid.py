"""Mermaid fences draw through the existing flow and sequence models."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
import time
import zipfile
import zlib
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook
from playwright.sync_api import sync_playwright

from artifactsmith.layout.diagram_parse import Flow, Sequence
from artifactsmith.layout.diagram_svg import LIMIT
from artifactsmith.layout.mermaid import parse
from artifactsmith.layout.render import render_layout
from artifactsmith.renderers import get_renderer
from artifactsmith.renderers.figures import fence_blocks
from artifactsmith.renderers.svg_sanitize import sanitize_svg_fragment
from artifactsmith.server import publish

_VIEW = re.compile(r'viewBox="0 0 ([0-9.]+) ')
_TEXT = re.compile(r"<text\b[^>]*>(.*?)</text>")
_DOC = (
    "Diagrams: ```mermaid flowchart/graph and sequenceDiagram are drawn as pictures; "
    "other Mermaid types show as code. ```flow and ```sequence also work."
)

_QUOTED = """```mermaid
flowchart TD
    T["Trigger"] --> W["Wait 45 seconds"]
    W --> P{"Valid?"}
    P -->|"Yes"| Y["Ship"]
    P -->|"No"| N["Stop"]
```
"""

_GRAPH = """```mermaid
graph TD
style A fill:#fff
subgraph pack
A[Open] --> B[Hold
the line] --> C[Next]
end
A & B --> D["Ship 🚀"]
```
"""

_SEQUENCE = """```mermaid
sequenceDiagram
    participant U as User
    actor S as Service
    U->>S: Start
    S-->>U: Done
    Note over U,S: Check the result
    loop Each item
        U->>S: Next
    end
```
"""


def _svg(markdown: str) -> str:
    html, _notes = render_layout(markdown, style="house", title="Diagram")
    return html


def _texts(svg: str) -> str:
    parts: list[str] = []
    for raw in _TEXT.findall(svg):
        parts.append(re.sub(r"<[^>]+>", "", raw))
    return " ".join(parts)


def _labels(svg: str) -> list[str]:
    return [re.sub(r"<[^>]+>", "", raw) for raw in _TEXT.findall(svg)]


def test_quoted_labels_draw_and_ids_stay_hidden():
    html = _svg(_QUOTED)
    assert "<svg" in html and "<pre>" not in html
    blob = _texts(html)
    for word in ("Trigger", "Wait 45 seconds", "Valid?", "Yes", "No", "Ship", "Stop"):
        assert word in blob
    shown = {label.strip() for label in _labels(html) if label.strip()}
    assert "T" not in shown and "W" not in shown and "P" not in shown
    assert all('"' not in label for label in shown)
    model = parse(_QUOTED.split("\n", 1)[1].rsplit("```", 1)[0])
    assert isinstance(model, Flow)
    assert [(edge.src, edge.dst, edge.label) for edge in model.edges] == [
        ("Trigger", "Wait 45 seconds", ""),
        ("Wait 45 seconds", "Valid?", ""),
        ("Valid?", "Ship", "Yes"),
        ("Valid?", "Stop", "No"),
    ]
    assert model.nodes[2].shape == "diamond"
    same = parse('flowchart TD\nA["Same"] --> B["Same"]\n')
    assert isinstance(same, Flow)
    assert len(same.nodes) == 2
    assert same.nodes[0].name != same.nodes[1].name
    assert same.nodes[1].name.replace("\u200b", "") == "Same"
    shapes = parse('flowchart TD\nA("Start") --> B([Mid]) --> C((End))\n')
    assert isinstance(shapes, Flow)
    assert [node.shape for node in shapes.nodes] == ["pill", "pill", "pill"]
    assert [node.name for node in shapes.nodes] == ["Start", "Mid", "End"]
    entity = parse('flowchart TD\nA["Tom &amp; Jerry<br/>show"] --> B[Ok]\n')
    assert isinstance(entity, Flow)
    assert entity.nodes[0].name == "Tom & Jerry show"


def test_graph_ignores_style_and_subgraph_and_joins_wrapped_labels():
    html = _svg(_GRAPH)
    assert "<svg" in html and "<pre>" not in html
    blob = _texts(html)
    assert "Open" in blob and "Hold the line" in blob and "Next" in blob and "Ship 🚀" in blob
    assert "style" not in blob.lower()
    assert "fill:#fff" not in html
    assert "subgraph" not in blob.lower()
    dashed = parse("flowchart LR\nA[One] -.-> B[Two]\n")
    assert isinstance(dashed, Flow) and dashed.edges[0].dashed and dashed.direction == "LR"
    labeled = parse("flowchart TD\nA -- Go --> B\n")
    assert isinstance(labeled, Flow) and labeled.edges[0].label == "Go" and not labeled.edges[0].dashed
    right = parse("flowchart RL\nA --> B\n")
    down = parse("flowchart BT\nA --> B\n")
    assert isinstance(right, Flow) and right.direction == "LR"
    assert isinstance(down, Flow) and down.direction == "TB"


def test_sequence_uses_actor_names_and_dashes_the_reply():
    html = _svg(_SEQUENCE)
    assert "<svg" in html and "<pre>" not in html
    blob = _texts(html)
    assert "User" in blob and "Service" in blob
    assert "Start" in blob and "Done" in blob and "Check the result" in blob and "loop Each item" in blob
    assert "participant" not in blob and "U" not in {label.strip() for label in _labels(html)}
    assert 'class="edge dash"' in html
    numbered = parse("sequenceDiagram\nautonumber\nU->>S: Start\nS-->>U: Done\n")
    assert isinstance(numbered, Sequence) and numbered.numbered
    page = _svg("```mermaid\nsequenceDiagram\nautonumber\nU->>+S: Start\nS-->>-U: Done\n```\n")
    shown = _texts(page)
    assert "1 Start" in shown and "2 Done" in shown
    assert "+" not in shown


def test_other_mermaid_types_stay_code_on_the_page_and_a_table_in_exports():
    klass = "```mermaid\nclassDiagram\nAnimal <|-- Duck\n```\n"
    wide = "```mermaid\nflowchart LR\n" + "\n".join(f"N{i} --> N{i + 1}" for i in range(29)) + "\n```\n"
    junk = "```mermaid\nnot a diagram\njust words\n```\n"
    for source, needle in ((klass, "classDiagram"), (wide, "N0 --&gt; N1"), (junk, "not a diagram")):
        html = _svg(source)
        assert '<pre class="asl-code">' in html and "<svg" not in html
        assert needle in html
        blocks = fence_blocks("mermaid", source.split("\n", 1)[1].rsplit("```", 1)[0])
        assert blocks is not None and blocks[0].kind == "table" and not blocks[0].svg
    classic = fence_blocks("mermaid", "classDiagram\nAnimal <|-- Duck\n")
    assert classic is not None and any("Animal" in cell for row in classic[0].rows for cell in row)
    steps = fence_blocks("mermaid", "\n".join(["flowchart LR", *[f"N{i} --> N{i + 1}" for i in range(29)]]))
    assert steps is not None and any("N0 to N1" in cell for row in steps[0].rows for cell in row)


def test_phone_width_stacks_inside_the_viewport():
    flow = "```mermaid\nflowchart LR\n" + " --> ".join(f"N{i}[Box {i}]" for i in range(14)) + "\n```\n"
    actors = "\n".join(f"participant P{i} as Person {i}" for i in range(6))
    messages = "\n".join(f"P{i}->>P{i + 1}: Step {i}" for i in range(5))
    sequence = f"```mermaid\nsequenceDiagram\n{actors}\n{messages}\n```\n"
    for source in (flow, sequence):
        html = _svg(source)
        assert "<svg" in html and "<pre>" not in html
        match = _VIEW.search(html)
        assert match is not None
        assert float(match.group(1)) <= LIMIT
    _browser(_svg(flow + "\n" + sequence), 390, 844)
    both = _svg(_QUOTED + "\n" + _SEQUENCE)
    _browser(both, 390, 844)
    _browser(both, 1280, 844)


def test_hostile_labels_are_escaped_or_the_fence_stays_code():
    hostile = """```mermaid
flowchart TD
    A["<script>alert(1)</script>"] --> B["javascript:alert(1)"]
    B --> C["url(https://evil.example/x)"]
    C --> D["</svg>"]
```
"""
    started = time.perf_counter()
    html = _svg(hostile)
    assert time.perf_counter() - started < 1
    assert html.lower().count("</svg>") == 1
    assert "<script" not in html.lower()
    assert "<image" not in html.lower()
    assert "<foreignobject" not in html.lower()
    assert "<use" not in html.lower()
    assert "href" not in html.lower()
    assert "&lt;script&gt;" in html and "javascript:" in html and "url(" in html
    cleaned = sanitize_svg_fragment(html)
    assert "<svg" in cleaned and "<script" not in cleaned.lower()

    huge = '```mermaid\nflowchart TD\nA["' + "<script>" + ("A" * 5000) + '"] --> B[Ok]\n```\n'
    started = time.perf_counter()
    fallen = _svg(huge)
    assert time.perf_counter() - started < 1
    assert '<pre class="asl-code">' in fallen and "<script" not in fallen.lower()

    many = "```mermaid\nflowchart TD\n" + "\n".join(f"A{i} --> B{i}" for i in range(2000)) + "\n```\n"
    started = time.perf_counter()
    _svg(many)
    assert time.perf_counter() - started < 1

    nested = "```mermaid\nflowchart TD\n" + "\n".join(f"subgraph s{i}\nend" for i in range(1000)) + "\nA --> B\n```\n"
    started = time.perf_counter()
    drawn = _svg(nested)
    assert time.perf_counter() - started < 1
    assert "<svg" in drawn and "subgraph" not in _texts(drawn).lower()
    assert "href" not in drawn.lower()


def test_long_labels_draw_and_a_megabyte_line_returns_immediately():
    node = "Step " + "x" * 72
    edge = "y" * 100
    assert len(node) == 77 and len(edge) == 100
    source = f'flowchart TD\nA["{node}"] -->|{edge}| B["Done"]\n'
    model = parse(source)
    assert isinstance(model, Flow)
    assert model.nodes[0].name == node
    assert model.edges[0].label == edge
    html = _svg("```mermaid\n" + source + "```\n")
    assert "<svg" in html and '<pre class="asl-code">' not in html
    assert node[:24] in html and edge[:24] in html
    clipped = parse('flowchart TD\nA["' + ("L" * 250) + '"] --> B[Ok]\n')
    assert isinstance(clipped, Flow)
    assert clipped.nodes[0].name.endswith("…") and len(clipped.nodes[0].name) == 200

    huge = "flowchart TD " + ("A --> B " * 200_000)
    assert len(huge) >= 1_000_000
    started = time.perf_counter()
    assert parse(huge) is None
    assert time.perf_counter() - started < 0.5


def test_a_later_label_replaces_a_bare_id_and_crossed_messages_draw():
    model = parse('flowchart TD\nA --> B\nA["Start here"]\n')
    assert isinstance(model, Flow)
    assert model.nodes[0].name == "Start here"
    assert model.nodes[0].shape == "box"
    assert model.edges[0].src == "Start here"
    kept = parse('flowchart TD\nA["Keep"] --> B\nA["Other"]\n')
    assert isinstance(kept, Flow) and kept.nodes[0].name == "Keep"
    seq = parse("sequenceDiagram\nA -x B: Stop\nB --x A: Halt\n")
    assert isinstance(seq, Sequence)
    assert [(step.label, step.dashed) for step in seq.steps] == [("Stop", False), ("Halt", True)]


def test_pdf_docx_and_xlsx_use_labels_not_raw_mermaid():
    body = "# Handoff\n\n" + _QUOTED + "\n" + _SEQUENCE
    pdf = get_renderer("pdf").render(title="Handoff", body=body).files["document.pdf"]
    assert pdf.startswith(b"%PDF")
    text = _pdf_text(pdf)
    for word in ("Trigger", "Wait", "seconds", "Valid?", "Yes", "User", "Service", "Start", "Done"):
        assert word in text
    assert "participant" not in text

    data = get_renderer("docx").render(title="Handoff", body=body).files["document.docx"]
    with zipfile.ZipFile(BytesIO(data)) as package:
        media = [name for name in package.namelist() if name.startswith("word/media/")]
        assert media and all(package.read(name).startswith(b"\x89PNG") for name in media)
        xml = package.read("word/document.xml").decode("utf-8")
    assert "participant" not in xml
    assert "Trigger" in xml or "User" in xml

    sheet: list[str] = []
    book = load_workbook(BytesIO(get_renderer("xlsx").render(title="Handoff", body=body).files["document.xlsx"]))
    for name in book.sheetnames:
        for row in book[name].iter_rows(values_only=True):
            sheet.extend("" if value is None else str(value) for value in row)
    joined = "\n".join(sheet)
    assert "User" in joined and "Start" in joined
    assert "participant" not in joined
    assert "->>" not in joined


def test_publish_docs_name_the_mermaid_fences():
    assert _DOC in (publish.__doc__ or "")
    formats = Path(__file__).resolve().parents[2].joinpath("docs", "formats.md").read_text(encoding="utf-8")
    assert "sequenceDiagram are drawn as pictures" in formats
    assert "other Mermaid types show as code" in formats


def _pdf_text(data: bytes) -> str:
    """Text from a WeasyPrint PDF. Glyphs are hex runs plus a ToUnicode map."""
    streams: list[bytes] = []
    for match in re.finditer(rb"/Length\s+(\d+)\s*>>\s*stream\r?\n", data):
        blob = data[match.end() : match.end() + int(match.group(1))]
        try:
            streams.append(zlib.decompress(blob))
        except zlib.error:
            streams.append(blob)
    mapping: dict[str, str] = {}
    for raw in streams:
        if b"beginbfchar" not in raw:
            continue
        for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", raw):
            mapping[src.decode().lower()] = bytes.fromhex(dst.decode()).decode("utf-16-be")
    parts: list[str] = []
    for raw in streams:
        if b" TJ" not in raw:
            continue
        chars = [mapping.get(glyph.decode().lower(), "") for glyph in re.findall(rb"<([0-9A-Fa-f]+)>", raw)]
        if any(chars):
            parts.append("".join(chars))
    return "\n".join(parts)


def _chrome() -> str | None:
    env = os.environ.get("CHROME_BIN") or os.environ.get("CHROMIUM_BIN")
    if env and Path(env).is_file():
        return env
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        found = subprocess.run(["which", name], capture_output=True, text=True, check=False)
        if found.returncode == 0 and found.stdout.strip():
            return found.stdout.strip()
    return None


def _browser(html: str, width: int, height: int) -> None:
    chrome = _chrome()
    assert chrome, "CHROME_BIN or a system chromium is required"
    with tempfile.TemporaryDirectory(dir=Path.home()) as folder:
        path = Path(folder) / "page.html"
        path.write_text(html, encoding="utf-8")
        errors: list[str] = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=chrome,
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            page = browser.new_page(viewport={"width": width, "height": height})
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
            page.goto(path.as_uri())
            scroll = page.evaluate("() => document.documentElement.scrollWidth")
            boxes = page.evaluate(
                """() => [...document.querySelectorAll('figure.asl-diagram svg')].map((node) => {
                    const rect = node.getBoundingClientRect();
                    return {left: rect.left, right: rect.right, width: rect.width};
                })"""
            )
            browser.close()
    assert errors == []
    assert scroll == width
    assert boxes
    for box in boxes:
        assert box["left"] >= -1
        assert box["right"] <= width + 1
        assert box["width"] > 8
