"""One stylesheet per style. The model never writes CSS."""

from __future__ import annotations

# Text on its own background. Tests check these pairs for WCAG AA (4.5:1).
CONTRAST_PAIRS: dict[str, tuple[tuple[str, str], ...]] = {
    "house": (
        ("#111c26", "#ffffff"),
        ("#111c26", "#f2f5f8"),
        ("#46566a", "#ffffff"),
        ("#46566a", "#f2f5f8"),
        ("#0d5c75", "#ffffff"),
        ("#0d5c75", "#f2f5f8"),
        ("#0d5c75", "#e1f0f5"),
        ("#111c26", "#e1f0f5"),
        ("#ffffff", "#0d5c75"),
        ("#17693f", "#ffffff"),
        ("#17693f", "#f2f5f8"),
        ("#b3261e", "#ffffff"),
        ("#b3261e", "#f2f5f8"),
        ("#8a4b00", "#ffffff"),
        ("#111c26", "#eef2f6"),
        ("#5b6b7d", "#ffffff"),
    ),
    "bold": (
        ("#0f1b2a", "#ffffff"),
        ("#0f1b2a", "#f2f5f8"),
        ("#3a4a5c", "#ffffff"),
        ("#3a4a5c", "#f2f5f8"),
        ("#0d5c75", "#ffffff"),
        ("#0d5c75", "#f2f5f8"),
        ("#17693f", "#ffffff"),
        ("#a8201a", "#ffffff"),
        ("#8a4b00", "#ffffff"),
        ("#5b6b7d", "#ffffff"),
        ("#ffffff", "#12304a"),
        ("#d6e4f0", "#12304a"),
        ("#e6edf3", "#12304a"),
        ("#9fc2dd", "#12304a"),
        ("#ffffff", "#1d4f91"),
        ("#ffffff", "#17693f"),
        ("#ffffff", "#8a4b00"),
        ("#ffffff", "#a8201a"),
        ("#ffffff", "#3a4a5c"),
        ("#ffffff", "#0d5c75"),
        ("#0f1b2a", "#ffffff"),
    ),
    "editorial": (
        ("#1a1a1a", "#faf7f2"),
        ("#1a1a1a", "#f3efe6"),
        ("#3a3a3a", "#faf7f2"),
        ("#3a3a3a", "#f3efe6"),
        ("#8f1d1d", "#faf7f2"),
        ("#8f1d1d", "#f3efe6"),
        ("#0d6b3d", "#faf7f2"),
        ("#0d6b3d", "#f3efe6"),
        ("#5b6b7d", "#faf7f2"),
        ("#6b5b4b", "#faf7f2"),
    ),
    "playful": (
        ("#1f1300", "#fff8ee"),
        ("#1f1300", "#ffd0c8"),
        ("#1f1300", "#cfe4ff"),
        ("#1f1300", "#ead7ff"),
        ("#1f1300", "#ffe08a"),
        ("#1f1300", "#c9f3df"),
        ("#1f1300", "#ffffff"),
        ("#1f1300", "#fff1d6"),
        ("#3f2a12", "#fff8ee"),
        ("#3f2a12", "#ffe08a"),
        ("#7f1d1d", "#fff8ee"),
        ("#7f1d1d", "#ffffff"),
        ("#7f1d1d", "#ffe08a"),
        ("#7f1d1d", "#ffd0c8"),
        ("#fff8ee", "#1f1300"),
        ("#ffe08a", "#1f1300"),
        ("#0d6b3d", "#fff8ee"),
        ("#b42318", "#fff8ee"),
        ("#5b6b7d", "#fff8ee"),
    ),
    "terminal": (
        ("#e6edf3", "#0f1720"),
        ("#e6edf3", "#17212c"),
        ("#9fb0c0", "#0f1720"),
        ("#9fb0c0", "#17212c"),
        ("#6cc3d9", "#0f1720"),
        ("#6cc3d9", "#17212c"),
        ("#7fd49a", "#0f1720"),
        ("#7fd49a", "#17212c"),
        ("#ff9a92", "#0f1720"),
        ("#ff9a92", "#17212c"),
        ("#f0c36a", "#0f1720"),
        ("#f0c36a", "#17212c"),
    ),
    "swiss": (
        ("#111111", "#ffffff"),
        ("#111111", "#fafafa"),
        ("#3f3f46", "#ffffff"),
        ("#3f3f46", "#fafafa"),
        ("#b3261e", "#ffffff"),
        ("#b3261e", "#fafafa"),
        ("#0d6b3d", "#ffffff"),
        ("#b42318", "#ffffff"),
        ("#5b6b7d", "#ffffff"),
        ("#52525b", "#ffffff"),
    ),
}
# Badge tones in the shared sheet. Every style includes these rules.
SHARED_TEXT_PAIRS: tuple[tuple[str, str], ...] = (
    ("#0d6b3d", "#e7f6ee"),
    ("#7a4e00", "#fff6e5"),
    ("#b42318", "#fdecea"),
    ("#0b5cab", "#e8f1fb"),
    ("#5b21b6", "#f3e8ff"),
    ("#3f3f46", "#f4f4f5"),
    ("#000000", "#ffffff"),
)
BADGE_PAIRS: tuple[tuple[str, str], ...] = (
    ("#17693f", "#e4f3ea"),
    ("#7a4300", "#fbefd9"),
    ("#a8201a", "#fbe7e5"),
    ("#0d5c75", "#e1f0f5"),
    ("#34478a", "#e9edf7"),
    ("#38485a", "#eceff3"),
)
# 3:1 UI boundaries. Hairlines in HAIRLINES are decorative separators and exempt.
UI_PAIRS: dict[str, tuple[tuple[str, str], ...]] = {
    "house": (
        ("#0d5c75", "#ffffff"),
        ("#69788a", "#ffffff"),
        ("#69788a", "#f2f5f8"),
    ),
    "bold": (
        ("#0d5c75", "#ffffff"),
        ("#69788a", "#ffffff"),
        ("#69788a", "#f2f5f8"),
        ("#ffffff", "#12304a"),
        ("#d6e4f0", "#12304a"),
    ),
    "editorial": (
        ("#8f1d1d", "#faf7f2"),
        ("#3a3a3a", "#faf7f2"),
        ("#6b5b4b", "#faf7f2"),
    ),
    "playful": (
        ("#1f1300", "#fff8ee"),
        ("#1f1300", "#ffffff"),
        ("#d9402e", "#fff8ee"),
    ),
    "terminal": (
        ("#6b7f93", "#0f1720"),
        ("#6cc3d9", "#0f1720"),
    ),
    "swiss": (
        ("#71717a", "#ffffff"),
        ("#b3261e", "#ffffff"),
        ("#111111", "#ffffff"),
    ),
}
GRAPHIC_PAIRS: dict[str, tuple[tuple[str, str], ...]] = {
    "house": (
        ("#0d5c75", "#ffffff"),
        ("#4a6fa5", "#ffffff"),
        ("#b36b00", "#ffffff"),
        ("#3f7d58", "#ffffff"),
        ("#6b7a8d", "#ffffff"),
        ("#a8201a", "#ffffff"),
    ),
    "bold": (
        ("#0d5c75", "#ffffff"),
        ("#4a6fa5", "#ffffff"),
        ("#b36b00", "#ffffff"),
        ("#17693f", "#ffffff"),
        ("#3a4a5c", "#ffffff"),
        ("#a8201a", "#ffffff"),
    ),
    "editorial": (
        ("#1a1a1a", "#faf7f2"),
        ("#8f1d1d", "#faf7f2"),
        ("#3a3a3a", "#faf7f2"),
        ("#6b5b4b", "#faf7f2"),
    ),
    "playful": (
        ("#d9402e", "#fff8ee"),
        ("#a86f00", "#fff8ee"),
        ("#0d6b3d", "#fff8ee"),
        ("#0b5cab", "#fff8ee"),
        ("#6d28d9", "#fff8ee"),
        ("#b45309", "#fff8ee"),
    ),
    "terminal": (
        ("#6cc3d9", "#0f1720"),
        ("#8aa4d6", "#0f1720"),
        ("#7fd49a", "#0f1720"),
        ("#f0c36a", "#0f1720"),
        ("#ff9a92", "#0f1720"),
        ("#9fb0c0", "#0f1720"),
    ),
    "swiss": (
        ("#b3261e", "#ffffff"),
        ("#52525b", "#ffffff"),
        ("#71717a", "#ffffff"),
        ("#111111", "#ffffff"),
        ("#3f3f46", "#ffffff"),
    ),
}
# Decorative separators. They are not text and not a UI boundary that must hit 3:1.
HAIRLINES: dict[str, frozenset[str]] = {
    "house": frozenset({"#d3dbe4"}),
    "bold": frozenset({"#d3dbe4"}),
    "editorial": frozenset({"#d9d2c5"}),
    "playful": frozenset(),
    "terminal": frozenset(),
    "swiss": frozenset({"#e4e4e7"}),
}

_PALETTES: dict[str, dict[str, str]] = {
    "house": {
        "bg": "#ffffff",
        "ink": "#111c26",
        "muted": "#46566a",
        "accent": "#0d5c75",
        "surface": "#f2f5f8",
        "tint": "#e1f0f5",
        "line": "#d3dbe4",
        "edge": "#69788a",
        "pos": "#17693f",
        "neg": "#b3261e",
        "warn": "#8a4b00",
        "font": '"Public Sans", Arial, "Helvetica Neue", sans-serif',
        "c0": "#0d5c75",
        "c1": "#4a6fa5",
        "c2": "#b36b00",
        "c3": "#3f7d58",
        "c4": "#6b7a8d",
        "c5": "#a8201a",
    },
    "bold": {
        "bg": "#ffffff",
        "ink": "#0f1b2a",
        "muted": "#3a4a5c",
        "accent": "#0d5c75",
        "surface": "#f2f5f8",
        "line": "#d3dbe4",
        "edge": "#69788a",
        "pos": "#17693f",
        "neg": "#a8201a",
        "warn": "#8a4b00",
        "font": '"Segoe UI", Arial, "Helvetica Neue", sans-serif',
        "c0": "#0d5c75",
        "c1": "#4a6fa5",
        "c2": "#b36b00",
        "c3": "#17693f",
        "c4": "#3a4a5c",
        "c5": "#a8201a",
    },
    "editorial": {
        "bg": "#faf7f2",
        "ink": "#1a1a1a",
        "muted": "#3a3a3a",
        "accent": "#8f1d1d",
        "surface": "#f3efe6",
        "line": "#d9d2c5",
        "edge": "#3a3a3a",
        "pos": "#0d6b3d",
        "neg": "#8f1d1d",
        "font": '"Newsreader", "Iowan Old Style", Palatino, "Palatino Linotype", serif',
        "c0": "#1a1a1a",
        "c1": "#8f1d1d",
        "c2": "#3a3a3a",
        "c3": "#6b5b4b",
        "c4": "#1a1a1a",
        "c5": "#8f1d1d",
    },
    "playful": {
        "bg": "#fff8ee",
        "ink": "#1f1300",
        "muted": "#3f2a12",
        "accent": "#d9402e",
        "surface": "#fff1d6",
        "line": "#1f1300",
        "edge": "#1f1300",
        "pos": "#0d6b3d",
        "neg": "#b42318",
        "font": '"Public Sans", Arial, "Helvetica Neue", sans-serif',
        "c0": "#d9402e",
        "c1": "#a86f00",
        "c2": "#0d6b3d",
        "c3": "#0b5cab",
        "c4": "#6d28d9",
        "c5": "#b45309",
    },
    "terminal": {
        "bg": "#0f1720",
        "ink": "#e6edf3",
        "muted": "#9fb0c0",
        "accent": "#6cc3d9",
        "surface": "#17212c",
        "line": "#6b7f93",
        "edge": "#6b7f93",
        "pos": "#7fd49a",
        "neg": "#ff9a92",
        "warn": "#f0c36a",
        "font": '"Atkinson Hyperlegible Mono", ui-monospace, Menlo, Consolas, monospace',
        "c0": "#6cc3d9",
        "c1": "#8aa4d6",
        "c2": "#7fd49a",
        "c3": "#f0c36a",
        "c4": "#ff9a92",
        "c5": "#9fb0c0",
    },
    "swiss": {
        "bg": "#ffffff",
        "ink": "#111111",
        "muted": "#3f3f46",
        "accent": "#b3261e",
        "surface": "#fafafa",
        "line": "#e4e4e7",
        "edge": "#71717a",
        "pos": "#0d6b3d",
        "neg": "#b42318",
        "font": '"Public Sans", Arial, "Helvetica Neue", sans-serif',
        "c0": "#b3261e",
        "c1": "#52525b",
        "c2": "#71717a",
        "c3": "#111111",
        "c4": "#b3261e",
        "c5": "#3f3f46",
    },
}

_BASE = """
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--font);font-size:16px;line-height:1.5;overflow-wrap:break-word;overflow-x:clip}
.asl-title,main{max-width:72rem;margin:0 auto;padding-left:1.25rem;padding-right:1.25rem;box-sizing:border-box}
.asl-title{padding-top:1.25rem;margin-bottom:1.2rem}
main{padding-top:0;padding-bottom:3rem}
p{max-width:68ch}
h1,h2,h3,h4{line-height:1.15;margin:0 0 .5rem}
h1{font-size:2.1rem}
h2{font-size:1.4rem;margin-top:1.4rem}
h3{font-size:1.15rem}
a{color:var(--accent)}
img{max-width:100%;height:auto}
.asl-title .dek{margin:.35rem 0 0;color:var(--muted);max-width:62ch}
.asl-hero{margin:0 0 1.25rem;padding:1rem 1.15rem;background:var(--surface)}
.asl-hero p{margin:0;font-size:1.15rem;line-height:1.45;max-width:62ch}
.asl-callout.verdict{font-size:1.08rem}
.asl-callout.verdict p{max-width:62ch}
.asl-section{margin:1.4rem 0}
.asl-grid{display:grid;gap:1rem;margin:1rem 0}
.asl-stat{padding:1rem 1.05rem}
.asl-stat .label{margin:0;font-size:.85rem;color:var(--muted)}
.asl-stat .value{margin:.15rem 0 0;font-size:clamp(1.15rem,5.2vw,1.8rem);font-weight:700;font-variant-numeric:tabular-nums;line-height:1.1}
.asl-stat .note{margin:.3rem 0 0;font-size:.85rem;color:var(--muted)}
.asl-stat.emph .value{font-size:clamp(1.15rem,5.2vw,2.3rem)}
.asl-stat.size-sm .value{font-size:1.3rem}
.asl-stat.size-lg .value{font-size:2.2rem}
.asl-stat.size-xl .value{font-size:3rem}
.asl-callout{margin:1rem 0;padding:.8rem 1rem}
.asl-callout-label{margin:0 0 .3rem;font-size:.78rem;font-weight:700}
.asl-callout p{margin:.35rem 0}
.asl-table-wrap{overflow-x:auto;max-width:100%;margin:1rem 0}
table{border-collapse:collapse;width:100%;margin:0;font-size:1rem;line-height:1.45}
th,td{padding:.65rem .8rem;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}
th{font-weight:600}
caption{caption-side:top;text-align:left;font-weight:600;padding:0 0 .35rem}
.num{text-align:right;font-variant-numeric:tabular-nums}
.pos{color:var(--pos)}
.neg{color:var(--neg)}
td .sub,th .sub{display:block;font-size:.82em;color:var(--muted);font-weight:400}
tfoot td,tfoot th{font-weight:700;border-top:2px solid var(--ink)}
.asl-badge{display:inline-block;padding:.05rem .45rem;border-radius:4px;font-size:.82rem;font-weight:600;background:var(--surface);color:var(--ink)}
.tone-green{background:#e7f6ee;color:#0d6b3d}
.tone-amber{background:#fff6e5;color:#7a4e00}
.tone-red{background:#fdecea;color:#b42318}
.tone-blue{background:#e8f1fb;color:#0b5cab}
.tone-violet{background:#f3e8ff;color:#5b21b6}
.tone-gray{background:#f4f4f5;color:#3f3f46}
.tone-accent{background:var(--surface);color:var(--accent)}
.asl-kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(11rem,1fr));gap:.75rem 1.25rem;margin:1rem 0}
.asl-kv .kv dt{margin:0;font-size:.78rem;color:var(--muted)}
.asl-kv .kv dd{margin:.12rem 0 0;font-weight:600}
.asl-timeline,.asl-steps{margin:1rem 0;padding:0}
.asl-timeline{list-style:none;border-left:2px solid var(--accent)}
.asl-timeline li{padding:0 0 .9rem 1rem}
.asl-timeline .when{margin:0;font-weight:700}
.asl-timeline .what{margin:.1rem 0 0}
.asl-steps{padding-left:1.4rem}
.asl-steps li{margin:.35rem 0}
.asl-quote{margin:1rem 0;font-size:1.25rem}
.asl-code{padding:.85rem 1rem;overflow-x:auto;max-width:100%;box-sizing:border-box}
.asl-code .lang{display:block;font-size:.75rem;color:var(--muted);margin-bottom:.3rem}
.asl-code code{white-space:pre;font-family:ui-monospace,Menlo,Consolas,monospace}
.asl-chart svg{width:100%;max-width:40rem;height:auto;display:block;overflow:hidden}
.asl-chart .bar{fill:var(--c0)}
.asl-chart .line{fill:none;stroke:var(--c0);stroke-width:2px}
.asl-chart .dot{fill:var(--c0)}
.asl-chart .axis{stroke:var(--line);stroke-width:1px}
.asl-chart .pie0{fill:var(--c0)}.asl-chart .pie1{fill:var(--c1)}.asl-chart .pie2{fill:var(--c2)}
.asl-chart .pie3{fill:var(--c3)}.asl-chart .pie4{fill:var(--c4)}.asl-chart .pie5{fill:var(--c5)}
.asl-chart text{fill:var(--ink);font-family:var(--font)}
.asl-list{margin:.4rem 0 1rem;padding-left:1.2rem}
.cols-2{columns:2;column-gap:1.5rem}
.asl-rule{border:0;border-top:1px solid var(--line);margin:1.4rem 0}
.g-1{grid-template-columns:minmax(0,1fr)}
.g-2{grid-template-columns:repeat(2,minmax(0,1fr))}
.g-3{grid-template-columns:repeat(3,minmax(0,1fr))}
.g-4{grid-template-columns:repeat(4,minmax(0,1fr))}
.g-2-1{grid-template-columns:2fr 1fr}
.g-1-2{grid-template-columns:1fr 2fr}
.g-3-2{grid-template-columns:3fr 2fr}
.g-3-1{grid-template-columns:3fr 1fr}
.sp-2{grid-column:span 2}.sp-3{grid-column:span 3}.sp-4{grid-column:span 4}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
summary{min-height:44px;display:flex;align-items:center;cursor:pointer}
"""

_TAIL = """
@media (max-width:40rem){
  .asl-grid[class*="g-"]{grid-template-columns:minmax(0,1fr)}
  .asl-grid.stats{grid-template-columns:repeat(2,minmax(0,1fr))}
  .asl-stat.long{grid-column:1 / -1}
  [class*="sp-"]{grid-column:auto}
  .cols-2{columns:1}
  .asl-title.variant-split{display:block}
  .asl-table-wrap.stack{overflow:visible}
  table.stack thead{display:none}
  table.stack tr{display:block;margin:0 0 .75rem;border:1px solid var(--line);padding:.45rem .65rem}
  table.stack td,table.stack th{display:block;border:0;text-align:left;padding:.2rem 0}
  table.stack td::before,table.stack th::before{content:attr(data-label);display:block;font-size:.75rem;color:var(--muted);font-weight:600}
  table.stack tfoot{display:block}
  table.stack tr.total-line{display:flex;flex-wrap:wrap;align-items:baseline;gap:.2rem .55rem;border:0;margin:0;padding:.35rem 0}
  table.stack tr.total-line td,table.stack tr.total-line th{display:inline;border:0;padding:0;font-weight:700}
  table.stack tr.total-line td::before,table.stack tr.total-line th::before{content:none}
  table.scroll{display:block;overflow-x:auto}
  pre,.asl-code{overflow-x:auto}
}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none;transition:none}
}
@media print{
  body,.asl-title,.asl-stat,.asl-callout,.asl-quote,.asl-code{background:#fff;color:#000;box-shadow:none}
  a{text-decoration:underline}
}
"""

_EXTRAS: dict[str, str] = {
    "house": """
body{font-size:1.0625rem;line-height:1.55}
h1{font-size:2.25rem;line-height:1.1}
h2{font-size:1.35rem;margin-top:2rem;font-weight:650;letter-spacing:-0.012em}
a{text-decoration:underline}
strong{font-weight:700;text-decoration:underline;text-decoration-color:var(--accent);text-decoration-thickness:.12em;text-underline-offset:.18em}
mark{background:var(--tint);border-radius:3px;padding:0 .15em}
.asl-hero{background:var(--tint);border-radius:6px}
.asl-title.variant-band{background:var(--surface);margin:0 auto 1.25rem;padding:1.5rem 1.25rem}
.asl-section.variant-card{border:1px solid var(--line);border-radius:6px;padding:.9rem 1rem}
.asl-callout{background:var(--tint);border-radius:6px}
.asl-callout.warn{background:#fbefd9}
.asl-callout.success{background:#e4f3ea}
.asl-callout.danger{background:#fbe7e5}
.asl-callout-label{font-size:1em;font-weight:700}
.asl-quote{font-size:1.3rem;margin-left:1rem}
.asl-quote+p{color:var(--muted)}
.asl-timeline{border-left-color:var(--edge)}
.asl-stat{border-top:1px solid var(--edge)}
.asl-stat[class*=tone-]{background:none;color:inherit}
.asl-stat .value{color:var(--ink)}
.asl-stat.emph .value{color:var(--accent)}
.asl-stat.tone-green .value{color:var(--pos)}
.asl-stat.tone-red .value{color:var(--neg)}
table{font-variant-numeric:tabular-nums}
.asl-table th{background:var(--surface);border-bottom:2px solid var(--ink)}
.asl-table.variant-striped tbody tr:nth-child(even){background:var(--surface)}
.tone-green{background:#e4f3ea;color:#17693f}
.tone-amber{background:#fbefd9;color:#7a4300}
.tone-red{background:#fbe7e5;color:#a8201a}
.tone-blue,.tone-accent{background:var(--tint);color:var(--accent)}
.tone-violet{background:#e9edf7;color:#34478a}
.tone-gray{background:#eceff3;color:#38485a}
.asl-code{background:#eef2f6;border-radius:6px}
.asl-code code{font-family:"Atkinson Hyperlegible Mono",ui-monospace,Menlo,Consolas,monospace;font-size:.92rem}
""",
    # Newlines are stripped in stylesheet(), so this stays under the 8192-byte cap.
    "bold": """
strong{font-weight:700;text-decoration:underline;text-decoration-color:var(--accent);text-underline-offset:.18em}
mark{background:var(--surface);border-radius:3px;padding:0 .15em}
.asl-title,.asl-hero-band,.asl-code,.asl-quote,.asl-table th{background:#12304a;color:#fff}
.asl-title{margin:0 auto 1.25rem;padding:2rem 1.25rem}
.asl-title h1{font-size:2.7rem}
.asl-title .dek,.asl-title a,.asl-hero-band a,.asl-code a,.asl-quote a{color:#d6e4f0}
.asl-title strong,.asl-hero-band strong,.asl-code strong,.asl-stat strong,.asl-callout strong,.asl-quote strong{text-decoration-color:#fff}
.asl-hero-band{border-radius:6px;padding:1rem;margin:0 0 1.2rem}
.asl-hero-band .asl-hero,.asl-hero-band .asl-callout{background:none;border:0;margin:0 0 .75rem;padding:0}
.asl-code,.asl-quote,.asl-stat,.asl-callout,.asl-risks li{border-radius:6px}
.asl-code{color:#e6edf3}
.asl-code .lang{color:#9fc2dd}
.asl-quote{padding:1rem 1.2rem}
.asl-callout{color:#fff;padding:1rem}
.asl-callout a,.asl-stat a{color:#fff}
.asl-callout.note{background:#0d5c75}
.asl-stat{background:#1d4f91;color:#fff}
.asl-stat .label,.asl-stat .note{color:#fff}
.asl-stat.tone-green,.asl-risks .tone-green,.asl-callout.success{background:#17693f}
.asl-stat.tone-amber,.asl-risks .tone-amber,.asl-callout.warn{background:#8a4b00}
.asl-stat.tone-red,.asl-risks .tone-red,.asl-callout.danger{background:#a8201a}
.asl-stat.tone-violet,.asl-stat.tone-accent,.asl-stat.tone-gray{background:#3a4a5c}
.asl-risks{list-style:none;padding:0;display:grid;gap:.65rem}
.asl-risks li{margin:0;padding:.7rem .85rem;color:#fff}
.asl-risks .risk-title{display:block;margin:0 0 .2rem}
.asl-risks .tone-blue{background:#1d4f91}
.asl-section.variant-card{background:#fff;border-radius:6px;padding:1rem}
""",
    "editorial": """
strong{font-weight:700;text-decoration:underline;text-decoration-color:var(--accent);text-decoration-thickness:.12em;text-underline-offset:.18em}mark{background:var(--surface);color:var(--ink);border-radius:3px;padding:0 .15em}
.asl-badge{border-radius:4px}
.asl-title{border-bottom:1px solid var(--ink);padding-bottom:.75rem}
.asl-title h1{font-size:3rem;font-weight:500;letter-spacing:-0.02em}
.asl-hero{background:transparent;border:0;border-radius:0;padding:.8rem 0;font-style:italic}
.asl-title.variant-split{display:grid;grid-template-columns:1.5fr .8fr;gap:1.5rem;align-items:end}
.asl-section h2{font-variant:small-caps;letter-spacing:.06em;font-size:1rem;padding-top:.45rem}
.asl-stat{padding:0}
.asl-stat .value{font-size:clamp(1.15rem,5.2vw,2.5rem);font-weight:500}
.asl-callout{font-style:italic;background:transparent}
.asl-quote{font-size:1.6rem;font-style:italic;margin-left:0}
.asl-table th{background:transparent;border-bottom:1px solid var(--ink)}
.asl-code{background:transparent;border:1px solid var(--line)}
p.drop{display:flow-root}
p.drop::first-letter{float:left;font-size:3.1rem;line-height:.8;padding-right:.35rem;color:var(--accent);font-weight:500}
.asl-quote.pull{font-size:1.65rem;margin:1.1rem 0 1.3rem}
""",
    "playful": """
strong{font-weight:700;text-decoration:underline;text-decoration-color:var(--accent);text-decoration-thickness:.12em;text-underline-offset:.18em}mark{background:var(--surface);color:var(--ink);border-radius:3px;padding:0 .15em}
.tone-accent{background:var(--surface);color:var(--ink)}
a{color:#7f1d1d}
.asl-code a{color:#ffe08a}
.asl-title h1{font-size:2.5rem;background:#ffe08a;display:inline-block;max-width:100%;box-sizing:border-box;padding:.15rem .45rem;border:2px solid #1f1300;border-radius:8px}
.asl-hero{background:#fff;border:2px solid #1f1300;border-radius:8px}
.asl-stat{background:#ffd0c8;border:2px solid #1f1300;border-radius:8px}
.asl-stat.tone-green{background:#c9f3df}
.asl-stat.tone-blue{background:#cfe4ff}
.asl-stat.tone-amber{background:#ffe08a}
.asl-stat.tone-violet{background:#ead7ff}
.asl-stat .label,.asl-stat .note,.asl-stat .value{color:#1f1300}
.asl-callout{border:2px solid #1f1300;border-radius:8px;background:#fff}
.asl-badge{border:2px solid #1f1300;border-radius:8px}
.asl-table{border:2px solid #1f1300;border-radius:8px}
.asl-table th{background:#ffe08a;color:#1f1300}
.asl-code{background:#1f1300;color:#fff8ee;border-radius:8px}
.asl-code .lang{color:#ffe08a}
.asl-quote{background:#fff;border:2px solid #1f1300;border-radius:8px;padding:.8rem 1rem}
.asl-section.variant-card{border:2px solid #1f1300;border-radius:8px;padding:.8rem 1rem}
""",
    "terminal": """
strong{font-weight:700;text-decoration:underline;text-decoration-color:var(--accent);text-decoration-thickness:.12em;text-underline-offset:.18em}mark{background:var(--surface);color:var(--ink);border-radius:3px;padding:0 .15em}
.asl-title h1{font-size:1.8rem}
.prompt{color:var(--accent);font-weight:700;margin-right:.35rem}
.asl-hero{background:var(--surface);border:1px solid var(--edge);border-radius:6px}
.asl-stat{background:var(--surface);border:1px solid var(--edge);border-radius:6px}
.asl-stat .value{color:var(--accent)}
.asl-callout{border:1px solid var(--edge);background:var(--surface)}
.asl-table th,.asl-table td{border-color:var(--edge);font-variant-numeric:tabular-nums}
.asl-code{background:var(--surface);border:1px solid var(--edge);color:var(--ink);border-radius:6px}
.asl-code .lang{color:var(--muted)}
.asl-quote{border-left:1px solid var(--accent);padding-left:.8rem}
.asl-badge{border-radius:4px;background:var(--surface);color:var(--ink)}
.tone-green{background:var(--surface);color:var(--pos)}
.tone-amber{background:var(--surface);color:var(--warn)}
.tone-red{background:var(--surface);color:var(--neg)}
.tone-gray,.tone-blue,.tone-violet,.tone-accent{background:var(--surface);color:var(--ink)}
""",
    "swiss": """
strong{font-weight:700;text-decoration:underline;text-decoration-color:var(--accent);text-decoration-thickness:.12em;text-underline-offset:.18em}mark{background:var(--surface);color:var(--ink);border-radius:3px;padding:0 .15em}
.asl-title{border-bottom:2px solid var(--ink)}
.asl-title h1{font-size:3.3rem;font-weight:800;letter-spacing:-0.035em;line-height:.95}
.asl-hero{background:transparent;border:0;border-radius:0;padding:.6rem 0}
.asl-hero.swiss p{font-size:1.55rem;font-weight:800;letter-spacing:-0.03em;max-width:28ch}
.asl-callout.swiss{font-weight:700}
.asl-stat{padding:.2rem 0}
.asl-stat .value{color:var(--accent);font-size:clamp(1.15rem,5.2vw,2.8rem);font-weight:800}
.asl-section{border-top:1px solid var(--ink);padding-top:.55rem}
.asl-callout{background:transparent;padding:.55rem 0}
.asl-table th,.asl-table td{background:transparent;border-bottom:1px solid var(--line)}
.asl-quote{font-size:2rem;font-weight:700;margin:.5rem 0}
.asl-code{border:1px solid var(--ink);background:#fff;border-radius:0}
.asl-badge{border-radius:0}
""",
}


def _root(palette: dict[str, str]) -> str:
    body = "".join(f"--{key}:{value};" for key, value in palette.items())
    return f":root{{{body}}}"


def sheet_extra() -> str:
    """Chart strokes and the phone table scroller.

    These rules are appended per page. Putting them in the shared sheet would
    push the bold stylesheet over its 8192-byte cap.
    """
    return (
        ".asl-sr{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}"
        ".asl-diagram{margin:1rem auto;max-width:100%}"
        ".asl-diagram svg{display:block;max-width:100%;height:auto;margin-inline:auto;overflow:hidden}"
        ".asl-diagram-notes{list-style:none;margin:.75rem 0 0;padding:0}"
        ".asl-diagram-notes li{margin:0 0 .7rem}"
        ".asl-diagram-notes .when{font-weight:700}"
        ".asl-diagram-notes .what{display:block;margin:.1rem 0 0}"
        ".asl-diagram text{fill:var(--ink);font-family:var(--font)}"
        ".asl-diagram .box{fill:var(--surface);stroke:var(--edge,var(--line));stroke-width:1.5px}"
        ".asl-diagram .hi{stroke:var(--accent);stroke-width:2.5px}"
        ".asl-diagram .edge{fill:none;stroke:var(--ink);stroke-width:1.5px}"
        ".asl-diagram .dash{stroke-dasharray:4 3}"
        ".asl-diagram .arrow{fill:var(--ink);stroke:none}"
        ".asl-diagram .wire{fill:none;stroke:var(--line);stroke-width:1.5px}"
        ".asl-diagram .track{fill:none;stroke:var(--line);stroke-width:2px}"
        ".asl-diagram .spine{fill:none;stroke:var(--accent);stroke-width:2px}"
        ".asl-diagram .dot{fill:var(--bg);stroke:var(--accent);stroke-width:2px}"
        ".asl-diagram .dot-hi{fill:var(--accent);stroke:var(--accent);stroke-width:2px}"
        ".asl-diagram .note{fill:var(--surface);stroke:var(--accent);stroke-width:1.5px}"
        ".asl-diagram .tag{fill:var(--bg);stroke:none}"
        ".asl-diagram .muted{fill:var(--muted)}"
        ".asl-chart .line.pie1{stroke:var(--c1);fill:none}"
        ".asl-chart .line.pie2{stroke:var(--c2);fill:none}"
        ".asl-chart .line.pie3{stroke:var(--c3);fill:none}"
        ".asl-chart .line.pie4{stroke:var(--c4);fill:none}"
        ".asl-chart .line.pie5{stroke:var(--c5);fill:none}"
        "@media (max-width:40rem){"
        ".asl-chart .minor{display:none}"
        ".asl-table-wrap.freeze table{width:max-content;min-width:100%;border-collapse:separate;border-spacing:0}"
        ".asl-table-wrap.freeze th,.asl-table-wrap.freeze td{white-space:nowrap}"
        ".asl-table-wrap.freeze th:first-child,.asl-table-wrap.freeze td:first-child{"
        "position:sticky;left:0;z-index:1;background:var(--bg);color:var(--ink)}"
        "}"
    )


def stylesheet(style: str, extra: str = "") -> str:
    """CSS for ``style``. ``extra`` is server-generated grid rules, still not model CSS.

    Newlines sit between rules, not inside values. Dropping them keeps bold
    under the 8192-byte cap without changing selectors or declarations.
    """
    palette = _PALETTES.get(style) or _PALETTES["house"]
    extra_block = _EXTRAS.get(style, "")
    css = _root(palette) + _BASE + extra_block + extra + _TAIL
    return css.replace("\n", "")


def grid_class(spec: str) -> str:
    parts = [part.strip() for part in spec.split(",") if part.strip()]
    if not parts or any(not part.isdigit() or int(part) < 1 or int(part) > 6 for part in parts):
        return "g-1"
    if len(parts) == 1:
        count = parts[0]
        return f"g-{count}" if count in {"1", "2", "3", "4"} else "g-1"
    return "g-" + "-".join(parts)


def grid_rule(spec: str) -> str:
    """A column rule for a spec that is not already in the base sheet."""
    cls = grid_class(spec)
    if cls in {"g-1", "g-2", "g-3", "g-4", "g-2-1", "g-1-2", "g-3-2", "g-3-1"}:
        return ""
    parts = [part.strip() for part in spec.split(",") if part.strip()]
    if len(parts) == 1 and parts[0].isdigit():
        columns = f"repeat({int(parts[0])},minmax(0,1fr))"
    else:
        columns = " ".join(f"{int(part)}fr" for part in parts if part.isdigit())
    if not columns:
        return ""
    return f".asl-grid.{cls}{{grid-template-columns:{columns}}}"
