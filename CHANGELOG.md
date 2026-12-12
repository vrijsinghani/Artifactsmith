# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Version numbers follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- The house style ships Public Sans (text) and Atkinson Hyperlegible Mono (code), both SIL OFL 1.1. Share and preview pages load them from this origin. `font-src` is `'self' data:` on the share response and on the export meta tag. PDF embeds the same files. DOCX keeps Calibri and Courier New, with ink headings (#111c26), accent links (#0D5C75), and a surface header (#F2F5F8). XLSX header rows are bold, filled with that surface, given a thin bottom edge, and frozen.
- HTML pages can host a video or a poster. `prepare_asset_upload` (permission `edit`) returns a 15-minute single-use PUT URL on the public share origin. The page names the file as `ast_<id>.<ext>`. Share and preview responses allow `img-src 'self' data:` and `media-src 'self'`. There is no autoplay. Markdown, PDF, DOCX, and XLSX do not play the file. Caps: 32 MiB per video, 2 MiB per image, 300 MiB and 40 files per artifact. Hosted tokens do not see the tool.
- Fast-path diagrams draw inline SVG for `flow`, `sequence`, `timeline`, and `tree`. `::: timeline` with `date | title | note` lines draws the same timeline. A long note is wrapped in full on the drawing, or listed in full under a compact timeline. Consecutive timeline blocks with nothing between them become one drawing. A fence or pipe block that does not parse becomes a list of steps and a server note, and one bad line is skipped instead of dropping a valid diagram. The raw diagram source is not printed. A `::: timeline` list stays a list. A diagram stays at its natural width, centered, and shrinks on a narrow column. A `chart` fence accepts a pipe table, and a chart that cannot be drawn becomes an HTML table instead of the raw lines.
- Fast-path charts draw an inline SVG with rounded axis ticks, gridlines, axis titles, a legend, and value labels on short series. Category labels thin, slant, or truncate instead of overlapping, and a missing point leaves a gap in a line. On a phone, a table with 3 or more columns and 6 or more rows scrolls sideways with the first column stuck, as do wider tables and tables longer than 8 rows. A 4-column table with fewer than 6 rows stays cards.
- Shared HTML pages show a quiet "Made with ArtifactSmith" footer linking to the GitHub repo. `AM_SHARE_CREDIT` (default `true`) turns it off. Exports, previews, and stored files do not include it.
- MCP tools publish OpenAI Apps annotations (`readOnlyHint`, `destructiveHint`, `openWorldHint`, and a title). `GET /.well-known/openai-apps-challenge` returns `AM_OPENAI_APPS_CHALLENGE` as plain text, or 404 when that variable is unset or empty.
- Cline can install ArtifactSmith from `llms-install.md`. The hosted server is listed first.
- `/try` is the page for the hosted copy ("Try it before you install"). `GET /trial` redirects there. The page, the link card, the shared-page footer, and the errors a hosted user sees no longer call it a trial. `POST /trial` and `/trial/verify` keep working.
- `artifactsmith stdio` serves the same MCP tools on stdin and stdout for a local client such as Claude Desktop or a Glama inspector. It does not listen, and it does not accept HTTP without a bearer token. `glama.json` names the maintainer. Store and model calls on stdio return an MCP error.
- `/trial` includes an Open Graph and Twitter card when `AM_API_URL` is a public `https` origin. The image is `GET /static/og-trial.png` with no token. A loopback or private origin omits the tags. The page stays `noindex`.
- `AM_TRIAL_SIGNUPS_PER_DAY` (default 300). Once that many trials are minted today, `/trial` says `today's trial spots are taken, back at 00:00 UTC`.
- `AM_TRIAL_EMAIL_VERIFY` (default `true`). Set it to `false` to show the trial token on submit, send no mail, and store the sign-up as unverified. Email, disposable-domain, per-address, and per-IP checks stay in place.
- Hosted trial at `/trial`, off until `AM_TRIAL_ENABLED=true`. A verified email gets one workspace token, shown once. Trial builds use `AM_TRIAL_MODEL` (default `anthropic/claude-haiku-5-5`) with a 16,000-token output cap and ignore the caller's model. Trial tokens cannot `publish`. Each trial has `AM_TRIAL_BUILD_LIMIT` builds (default 20) and `AM_TRIAL_BUILDS_PER_HOUR` (default 10). Internal tokens keep `AM_BUILDS_PER_HOUR` (default 20). `AM_TRIAL_DAILY_USD` (default 10) holds each trial build's worst-case cost before it runs and settles to the measured cost after. Trial jobs use at most one of the `AM_MAX_BUILDS` slots. Trial share links last at most 30 days. Trial pages add a noindex tag and an abuse footer (`AM_TRIAL_ABUSE_EMAIL`). Gmail dots and +tags count as one address. Idle trial workspaces are deleted after `AM_TRIAL_RETENTION_DAYS` (default 30).
- My pages at `/app/` on the API origin. Paste a token to get an HttpOnly, SameSite=Strict session cookie (Secure when the public API URL is https). The page lists that workspace only, with search and a status filter, and a read-only detail page for versions and build jobs.
- `inspect` takes optional `include_content`. When set, it returns the stored text of that version for the caller's workspace, capped at the same character limit as publish. PDF, DOCX, and XLSX return `content.md` and do not inline the binary.
- `publish` takes an optional `note`. Inspect shows it beside `Published a finished page.` The note is not the sentence a later edit sends to the model.
- `create` `mode=fast` renders a first HTML page from Markdown (`::: ` blocks) in the chosen style; `mode=full` stays the default (`AM_BUILD_MODE`).
- `publish` stores a finished HTML or Markdown page without a model call, through the same safety checks, renderer, and version, share, and preview path as a build.

### Fixed

- A Markdown page draws a `mermaid` flowchart, graph, or sequenceDiagram as a picture, including on a phone. A label of up to 200 characters is drawn and a longer one is clipped. A fence longer than 20,000 characters, or a line longer than 4,000, stays code. Other Mermaid types stay code on the page and a table in PDF, Word, and Excel. Node text is the label, and a sequence is no longer a one-column dump of the fence.
- An edit that refreshes, updates, regenerates, or rebuilds the dashboard, page, or report with the latest data skips the patch timeout and rewrites the page.
- PDF and Word export draw chart and diagram fences as images (PNG with alt text in DOCX) instead of printing the fence. A chart or diagram that cannot be drawn, including a Mermaid xychart or flowchart, becomes a table. The PDF and DOCX prompt names the chart and diagram fences and says Mermaid is not supported. Category labels on a chart with 12 or fewer categories are slanted or shortened instead of dropped.
- A timeline accepts `Oct 10: Blog topics approved` as well as `date | title | note`, and the PDF and DOCX prompt shows that line. A diagram that cannot be drawn keeps its lines as a list or table. A chart series of only years stays ungrouped (`1998`); a mixed series groups every value (`2,010` beside `1,840`). Wrapping quotes are removed from chart labels.
- A summary that copies a prompt placeholder, including "one or two sentences", is replaced with the first sentence of the page. The fallback is plain text: tags are removed, HTML entities stay escaped, and a link keeps its text without the URL. A table-only page uses its title, or a short sentence, instead of an empty summary. The fast-path summary slot is `<one sentence>`. A stat value longer than 24 characters is split into the value and a note only when it starts with a number or amount, and the stat example shows a short note again.
- A chart that falls back to a table escapes cell text when the table is built. The fast-path prompt again shows a short sequence diagram beside the multi-line timeline.
- Chart tick labels no longer sit on the first category label, and a rotated axis title stays inside the drawing. Small values keep enough digits to stay accurate (`$0.018` does not become `$0.02`), tick labels share one precision and do not collide, and chart text stays at least 11px on a phone.
- Up to AM_TRIAL_FREE_NEEDS_INPUT (default 5) needs_input jobs per token do not use a build; after that they do. The reservation stays, so the daily spend cap and the hourly limit still count it. A failed job still uses one build. The `create` tool and the `/try` token page tell the agent to pass its notes as `source_content`. A hosted `needs_input` status card includes `free_retries_left`.
- Hosted page, home page, and README copy uses plain sentences. The link-card description no longer tells an origin story.
- The Claude Desktop trial snippet keeps the bearer token in `AUTH_HEADER`, so Windows Claude Desktop and Cursor do not split a space inside an mcp-remote argument. The Cursor snippet stays a URL plus headers. The token page names Claude Desktop's Add custom connector route.
- The trial token page includes a Claude Desktop snippet that runs `mcp-remote`, and a Claude Code snippet that uses HTTP. Sign-in mail `Message-ID` uses the domain of `AM_SMTP_FROM`. Served trial pages add `noindex` even when another robots meta is already present. A trial token's tool list omits `publish`. Trial sign-ups group IPv6 clients by `/48`. My pages login stays `/64`.
- `/trial` and `/app` send `Referrer-Policy: same-origin`. An `Origin: null` form post is accepted only when `Sec-Fetch-Site` is `same-origin`. Trial build limits count reservation rows, so deleting an artifact does not reset them. Opening a magic link does not use it up; the "Show my token" button does. Sign-in mail includes `Date` and `Message-ID`. A model call that spent tokens settles that cost, or keeps the hold when the provider omits usage. Trial page CSS cannot hide the abuse footer. The token page names the free-build count and wraps Claude Desktop, Cursor, and generic MCP snippets. Idle trial cleanup also runs hourly.
- A realistic `asmb_` token fails the secret check with or without `Bearer`, including inside a code block or URL and when a zero-width character splits it. `asmb_...`, `asmb_…`, `Bearer <token>`, `YOUR_TOKEN`, `$AM_TOKEN`, and `${AM_TOKEN}` still pass.
- A `needs_input:` content-check failure keeps that prefix and the check name, and drops hosts, raw URLs, and credentials from the stored job error.
- Stylesheet newlines between rules are removed so the bold sheet has room under its 8192-byte cap. Selectors and declarations are unchanged.
- `unshare` with a version reports the share that is still live. `state` is `shared`, with `url` and `follows`, while the follow-latest link remains, and `not_shared` only when no public link remains.
- My pages login limits group IPv6 clients by `/64`. Each IPv4 address stays its own bucket. An IPv4-mapped IPv6 address counts as that IPv4 address.
- My pages login limits use the client address from `X-Real-IP` or the rightmost `X-Forwarded-For` hop only when the connecting peer is in `AM_TRUSTED_PROXIES`, and a second limit applies to a hash of the token prefix. The catalog pages past 50. Times show in America/New_York, or a zone the viewer sets, with that zone named on the page.
- A new version of a pdf, docx, or xlsx artifact keeps that format when `format` is omitted and the page is markdown. Format inference still applies to html and markdown artifacts.
- The bare-HTML warning says `little CSS` when a style block is present and `no CSS` when the page has none.
- `publish` infers `format` when it is omitted. Markdown and no HTML is markdown and is styled on open. HTML alone stays HTML. Both fields on a new artifact keep HTML as the page. Both fields on a new version keep the artifact's format.
- A finished `edit` or `publish` version updates the artifact `display_name` when a new name is passed, or when the page title changed and no name was passed. The catalog card and the latest share page's `<title>` and `og:title` use that name. The slug stays the same. A failed version does not rename the artifact.
- Publish Markdown with `format=markdown` to get a styled page (`style` defaults to house and is applied when the page is opened). Raw HTML is shown exactly as given. HTML with little or no CSS returns `warning`.
- An existing public `/s/` link serves the latest done version of that artifact. Passing `version` or `pin` keeps a separate link on one version. The page is still 404 when the served file does not match its recorded sha256.
- An inline screenshot (`data:image` png, jpeg, gif, webp, or avif, base64, on an `img` `src` or `srcset`, or a Markdown image) publishes and shows on the share page. Other `data:` URLs, including SVG, stay blocked. A bad or oversized image fails the job instead of dropping the picture quietly.
- A published document title keeps its spaces. Markup in the title is escaped once in the page. An as-is HTML publish does not turn bare URLs into links. When the job is done, `status` and `inspect` list `safety_changes` for each safety edit that changed the page. `escaped_title` is listed only when the stored title text differs from the title that was submitted. Markdown linkify counts angle-bracket destinations, and a markdown sanitizer rewrite other than a new link is `stripped_markup`. A failed manifest read on a done publish sets `manifest_error` to `store_read_failed` instead of looking like a page with no safety edits.
- A shared or previewed markdown artifact opens as sanitized, house-styled HTML. The stored Markdown stays at `?raw=1` and `document.md`. Existing markdown artifacts render on open; their stored bytes and share hash are unchanged.
- `publish` and `edit` may set a different supported `format` on a new version. The artifact id and slug stay the same. When that version finishes, the artifact's format updates. Older versions keep their own format. An unknown format is rejected.
- Bearer checks let `Bearer asmb_...` and `Bearer asmb_…` through, and still flag a bare `asmb_`, extra dots, or a token that continues after the ellipsis.
- A failed content check stores the check name and drops copied attribute values, hosts, and raw URLs. Any other build failure still stores only the exception class.
- A long line in a bold code box scrolls inside that box at phone width, and the page does not scroll sideways.
- A finished HTML document, or a request to publish HTML unchanged, stays on the full build when mode is omitted. Fast mode's HTML refusal tells the caller to use publish or mode=full.
- Only a request to publish that HTML as-is skips fast mode. Mentioning HTML beside "unchanged" or "do not add" stays fast. A fast HTML refusal says to publish HTML as-is with the publish tool or mode=full.
- Automatic charts skip approximate cost columns such as "~$310" and "Est. cost" when a real money column is present, and do not chart an estimate column on its own.
- Chart labels match whole words, so Corporate, Wholesale, and Paid search are names; a blank unit is not money; chart text reads "412 clicks".
- Fast pages stay within a phone width without splitting short words; `AM_FAST_STYLES` can default named styles to fast; drop caps and charts skip code-heavy paragraphs, partial measure names, and non-currency columns.
- Fast pages take on each style's own design. A table draws a bar chart for its one main amount when the page has none; mixed facts, years, IDs, and ranks stay tables.
- Fast layout rendering runs in the killable child with the render timeout and output cap. Bracket runs stay linear, colspan stops at 12, and a table wider than 24 columns or 5,000 cells is clipped. Plain Markdown gains a hero or verdict band, a stat strip, status badges, and a single-line total row on a phone. `callout`, `tip`, and `info` are note aliases. A ` ```html ` fence stays code.
- Share, preview, and download responses set CSP `sandbox allow-popups allow-popups-to-escape-sandbox allow-top-navigation-by-user-activation` (with `script-src 'none'`) so a left click on an external link opens a new tab.
- Reply parsing keeps marker lines that belong to the page, keeps a complete file that omits `===END===`, reads a summary that follows the file, and refuses a file with no visible text or with page content left after the end marker.
- OpenAI secret checks flag classic `sk-` keys and hyphenated `sk-proj-`, `sk-svcacct-`, and `sk-admin-` keys that contain a digit, and still ignore hyphenated prose such as `sk-learn` and `sk-your-openai-api-key-goes-here`.
- Document `create` `slug` and `display_name` (what they are, when they are required, their limits, and an example) plus `export`, `share`, `unshare`, and `delete`; Markdown export keeps sanitizer-allowed links as `[text](url)`.
- Bearer secret checks skip prose and placeholder shapes (`Bearer token`, `YOUR_API_KEY`, `your-api-key-goes-here`) instead of a character-length floor, and still flag short hex, base62, and padded base64. Secret scans also check a copy with HTML entities decoded and invisible characters removed.
- Single-file HTML (and clearly Markdown) builds recover when the model omits `===FILE: …===` but still emits a complete document. The recovered body still runs through the same sanitizer, checkers, and secret scan.
- PDF and DOCX render inline Markdown emphasis (bold, italic, inline code) instead of raw `**` markers.
- PDF wraps long code lines so they are not clipped at the page edge.
- XLSX stores ints, decimals, currency, and percents as numbers with matching formats; identifier columns and long digit strings stay text.
- XLSX uses the heading above each table as the sheet name (Excel-safe, 31 characters, deduplicated; `History` reserved).

### Changed

- The landing page uses the house palette, Public Sans, and Atkinson Hyperlegible Mono (#120). Bold, editorial, playful, terminal, and swiss follow the same design rules (#121). Bold uses a solid dark band instead of a gradient hero. Terminal uses a muted dark page instead of neon green or fake windows. Editorial loads Newsreader (SIL OFL).
- The edit patch call times out after `AM_EDIT_PATCH_TIMEOUT_S` seconds (default 45) and then falls back to a full rewrite.
- `token perms` adds, removes, or lists permissions on an existing token (one audit line per change; the token value stays the same); over-long `summary` and `assumptions` are rejected when the call arrives; a job that fails because the artifact is being deleted clears its stored page.
- HTML and Markdown render in-process; PDF, DOCX, and XLSX stay in a fresh killable child, and XLSX builds its Markdown parser once per file.
- Edits return a find/replace patch (`===PATCH===` with `<<<FIND>>>` / `<<<REPLACE>>>` / `<<<END>>>`) applied to the base file, and fall back to the existing full-file prompt in the same job when the patch does not apply or fails checks. A move must change markup, not CSS order; the patch call times out after `AM_EDIT_PATCH_TIMEOUT_S` seconds. A missing end marker before the next block is closed in place, and a hunk or result that still contains patch markers is rejected.
- HTML sanitizer keeps a drawing-only inline SVG subset so charts survive; scripts, fetches, and active SVG stay blocked.
- CSS sanitizer keeps SVG paint properties so class-colored charts render; `url()` paint is still dropped.
- HTML exports start with a no-fetch CSP meta tag; pages over 2 MB are rejected; SVG roots/elements/text/nesting are capped.
- DOCX/XLSX strip C0 controls (except tab/LF/CR) in titles, sheet names, and body text.
- Blocked Markdown autolinks (including mailto) render as safely fenced inline code instead of vanishing.
- Authority-confused Markdown destinations (separators before `@`, scheme splits) are neutralized before parse.
- Raw HTML URL-bearing attributes on real tags are parsed with an HTML tokenizer and dropped when blocked or confused; public tags stay as written. Shown-as-code `href=` / `src=` snippets are not treated as links.
- Tailscale MagicDNS names (`*.ts.net`) are treated as private hosts when private-link blocking is on.
- Raw HTML `srcset` / `ping` split on ASCII whitespace only (so C0 separators inside a candidate URL stay part of the URL); abrupt HTML comment ends are normalized so following tags are still checked on Python 3.11/3.12.

## [0.1.0] - 2026-10-10

### Added

- MCP server tools: create, status, edit, inspect, export, share, unshare, delete.
- Workspace-scoped hashed tokens with permission sets.
- HTML house-style builder. Attribution for Humanizer and frontend-design is in `NOTICE`.
- Renderers for Markdown, PDF (WeasyPrint), DOCX (python-docx), and XLSX (openpyxl).
- Shared output checks: script and URL strip, private-link and secret rejection, size and time caps.
- Compose stack with an internal object store.
- GitHub Actions: ruff, mypy, pytest with coverage, denylist, Docker build, pip-audit, Trivy, compose smokes.
- Docs: architecture, threat model, operations, formats.
- CONTRIBUTING, SECURITY, CODE_OF_CONDUCT, issue and PR templates, Makefile, pre-commit.
- Configurable host publish bind (`AM_BIND_ADDRESS`) with LAN and reverse-proxy docs, plus a CI smoke that hits a non-loopback address.
- Request and model-output size caps; idempotency keys tied to the request fingerprint with a conflict on reuse; quota checked when admitting a build.
- `LICENSE`, `NOTICE`, and `licenses/` in the Docker image; Trivy image scan; broader denylist coverage.
- Stronger private-link rejection (IPv6, alternate IPv4 spellings, CGNAT, wildcard DNS). Loopback-only listen by default outside compose. Default MCP Host allow-list for local serve.
- Six HTML style presets (`house`, `bold`, `editorial`, `playful`, `terminal`, `swiss`) and `AM_DEFAULT_STYLE` (#12).

### Changed

- Public `http://` and `https://` links to global hosts are kept in HTML, Markdown, PDF, DOCX, and XLSX so documents can cite outside sources. Private/loopback hosts and dangerous schemes stay blocked. Images, CSS, fonts, and iframes remain self-contained (no remote fetch when an export is opened).
- Markdown link sanitization uses CommonMark tokens (`markdown-it-py`) instead of regexes so titled images, whitespace-in-parens, and titled/whitespace reference destinations are neutralized correctly; text-token escapes are preserved on serialize with a fail-closed re-parse check; href classification de-obfuscates for scheme checks while emission never HTML-unescapes or percent-decodes (so ``&section=`` stays intact); emit hosts must agree across de-obfuscated, urllib, and WHATWG-style parses (userinfo rejected); remote image syntax becomes a normal link; bare URLs are not linkified inside code; reserved private DNS suffixes and IPv4-in-IPv6 forms are treated as private.
- Builder prompts for every format tell the model to cite public http(s) sources as labelled links (outside images become links); README MCP tool table matches the server; create example source supports its request; uninstall uses `docker compose down --volumes --rmi all`.
- `create` defaults: `kind=web_static`; slug derived from `display_name` when omitted (and the reverse). Remote `<img src>` becomes a clickable link in every format. Protocol-relative markdown citations upgrade to `https://`.
- `compose.yaml` restores `env_file: .env` so documented settings (`AM_SHARE_URL`, limits, `*_FILE`) reach the server.
- `compose.yaml` reads LLM and object-store credentials from `.env`. `./scripts/ensure-local-env.sh` fills empty store keys without corrupting a final line that lacks a trailing newline.
- Storage image pinned to `rustfs/rustfs:1.0.1` by digest.
- `AM_LLM_BASE` accepts a host root with or without a trailing `/v1`.
- HTML exports use an nh3 allowlist sanitizer; XLSX cells are written as literals; WeasyPrint (≥70) uses a deny-all URL fetcher.
- Renderers run in killable subprocesses; delete is serialized against new builds; job enqueue is thread-safe.
- Invalid integer/boolean env settings fail closed. `revoke_previews` expires private `/p/` links.
- Unit tests run on Python 3.11 and 3.12. Type checking uses `mypy --strict`.
- HTML sanitizer keeps page styling (CSS variables, `@media`, grid) while blocking remote fetches (#9).
- Phone table labels and a fixed viewport meta survive sanitization (#10).
- `mcp` pinned below 2 so FastMCP keeps working (#13).
- Python 3.14 and Debian 13 base image.

### Removed

- The canned Chat Completions endpoint from the shipped package, the CLI, `compose.yaml`, and the server image. Tests keep a fake chat model under `tests/support/` started by `compose.test.yaml`.

### Security

- Preview origin sends no cookies and sets `script-src 'none'`.
- Compose publishes API and preview on `127.0.0.1` only.
- The process does not send usage data anywhere.
- Configurable MCP Host/Origin allow-lists via `AM_ALLOWED_HOSTS` / `AM_ALLOWED_ORIGINS`.

[Unreleased]: https://github.com/vrijsinghani/artifactsmith/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/vrijsinghani/artifactsmith/releases/tag/v0.1.0
