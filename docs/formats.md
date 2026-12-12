# Output formats

You pick a format when you create an artifact. HTML is the default. Markdown, PDF, Word (DOCX), and Excel (XLSX) are also available. Every format runs the same checks: scripts are stripped, public http(s) citations may remain as clickable links, private-link hosts and likely secrets fail the build, and size and time caps apply. Images and other subresources stay self-contained so a file opens offline.

## How a file is produced

The model writes content. A renderer on the server turns that content into bytes. You do not get model-written code executed, and the renderer does not fetch the network. Want a styled page? Pass Markdown to `publish` and it is styled automatically (omit `format` when you pass markdown and no html; house style by default, applied when the page is opened). You can still pass `format=markdown`. Or call `create` with `source_content`. Raw HTML in `publish` is shown exactly as given. `publish` skips the model. HTML is the page when the format is html. Markdown is the page for `markdown`, `pdf`, `docx`, and `xlsx`. That page uses this same renderer and the same checks. PDF, DOCX, and XLSX do not use the HTML style sheet. Pass `format` when you want pdf, docx, or xlsx.

`artifactsmith.renderers.Renderer` is the contract.

`format` is the wire name: `html`, `markdown`, `pdf`, `docx`, or `xlsx`.

`model_filename` is the name the model must put in `===FILE: …===`.

`render(title, body)` returns a `RenderOutput`.

`get_renderer(fmt)` looks up the implementation. `create(..., format=)` stores the choice on the artifact. `edit` keeps that choice.

## Libraries

| Format | Library | License | Notes |
| ------ | ------- | ------- | ----- |
| HTML | none (sanitize, then store) | | The house-style prompt already emits a complete document. |
| Markdown | stdlib | | Stored as UTF-8 text. |
| PDF | WeasyPrint ≥70 | BSD-3-Clause | HTML and CSS to PDF through Pango and Cairo. ObjectFetcher is the object API. |
| DOCX | python-docx | MIT | Writes Office Open XML. |
| XLSX | openpyxl | MIT | Markdown tables become sheets named from the heading above each table (Excel-safe, 31 chars, deduplicated). Numeric cells are numbers (currency/percent formats; IDs with leading zeros stay text). Remaining prose goes on a Notes sheet. |

WeasyPrint needs Pango, Cairo, GdkPixbuf, and a font. `docker/Dockerfile` installs those packages.

The house style uses two fonts that ship with the app, Public Sans for text and Atkinson Hyperlegible Mono for code. Both are SIL OFL 1.1. A share or preview page loads them from `/s/_fonts-assets/` on the same origin. The PDF renderer embeds those files and still refuses every other URL. Word keeps Calibri and Courier New. Excel header rows use the house surface fill, a bold font, a thin bottom edge, and a frozen header. A download still opens when the viewer has no copy of the font files, because the page names a system font after the bundled one.

PDF uses WeasyPrint because it runs in the slim image without Chromium. Browser print-to-PDF would add a browser. ReportLab would mean laying out the page without CSS.

## Prompts

`html` uses the house-style system prompt and `===FILE: index.html===` when `mode` is `full` (the default). `mode=fast` asks for `===FILE: page.md===` and the server renders `index.html` in the selected style. `AM_FAST_STYLES` can make `fast` the default for named styles when `mode` is omitted. A complete HTML document in the source, or a request to publish that HTML as-is, stays on `full` when `mode` is omitted. Mentioning HTML beside "unchanged" does not. `tests/unit/test_house_style.py` locks the prompt markers and the safety checks.

`markdown`, `pdf`, `docx`, and `xlsx` use a content prompt and `===FILE: content.md===`. Writing rules stay. Visual HTML rules do not apply.

Diagrams: `` ```mermaid `` flowchart/graph and sequenceDiagram are drawn as pictures; other Mermaid types show as code. `` ```flow `` and `` ```sequence `` also work.

PDF, DOCX, and XLSX store the rendered file and `content.md`. `edit` loads `content.md` as the base file.

## Safety

`artifactsmith.renderers.safety` runs inside `builder.run_build` and `builder.publish_page`.

Likely secrets fail the build (PEM keys and common cloud, GitHub, Slack, and OpenAI token shapes).

When `AM_BLOCK_PRIVATE_LINKS=true`, private, loopback, and link-local hosts fail the build.

When `AM_ALLOWED_LINK_DOMAINS` is set, any other host fails the build.

`<script>` tags are stripped. An HTML page may name a hosted video or poster that was uploaded with `prepare_asset_upload` (`ast_<id>.mp4`, `.webm`, `.png`, `.jpg`, or `.webp`). The file is served from the share link. It is not embedded in the download. Markdown, PDF, DOCX, and XLSX do not play it. Public `http://` and `https://` links to global hosts are kept so research write-ups can cite sources. Host checks use urllib plus a WHATWG-style approximation (`href_host`); agreement guarantees accepted links do not reach private hosts — it does not claim every accepted link is browser-valid. HTML adds `rel="noopener noreferrer nofollow"` and `target="_blank"` on those external links. In-page fragment links (`#section`) stay on the page. Markdown may linkify bare URLs outside code. Protocol-relative `//host` is upgraded to `https://` when the host is public. Remote image syntax (`![…](https://…)`) and remote `<img src>` become a normal clickable link to the image URL (alt text, or `image`, as the label) in HTML, Markdown, PDF, DOCX, and XLSX — nothing loads the image on open. PDF emits link annotations without fetching. DOCX and XLSX write plain hyperlinks (XLSX never uses `=HYPERLINK()` formulas; when a cell has several public URLs, the first is the cell hyperlink and the others stay visible as text). Tip: put each link in its own cell so every citation stays clickable. `javascript:`, `vbscript:`, `data:`, `file:`, and obfuscated forms of those schemes are neutralized. CSS `url()`, fonts, and iframes are not allowed — documents stay self-contained. HTML still has to be a complete document.

`AM_RENDER_TIMEOUT` kills a PDF, DOCX, or XLSX render that exceeds the deadline. HTML and Markdown render in-process (they only encode already-capped text). `AM_MAX_OUTPUT_BYTES` caps stored bytes for every format.

Renderers do not call `httpx` and do not open sockets. WeasyPrint receives an in-memory HTML string with `base_url="."`, a deny-all URL fetcher, and no remote stylesheets.
