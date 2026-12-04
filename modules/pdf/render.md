# pdf — a document for people

Any document for people (a report, a guide, a summary, a handout) is one JSON spec. The script builds `<name>.html` by the template (`template.html`, `document.css`), prints it to `<name>.pdf` in headless Chrome/Chromium and, with `--md`, writes the same spec as Markdown. HTML is only a step: the result is the PDF, the Markdown — its text for a reader without the PDF and for the next role.

```bash
python3 {DF}/modules/pdf/pdf.py build <spec.json> --out <dir>                 # document.html and document.pdf in <dir>
python3 {DF}/modules/pdf/pdf.py build <spec.json> --out <dir> --name brief --md <dir>/brief.md   # brief.html, brief.pdf, brief.md
python3 {DF}/modules/pdf/pdf.py build <spec.json> --out <dir> --html-only
python3 {DF}/modules/pdf/pdf.py build <spec.json> --out <dir> --root <dir>   # image blocks may take files from <dir>
python3 {DF}/modules/pdf/pdf.py check <spec.json>               # errors with the block path: sections[1].blocks[2] (chart): …
python3 {DF}/modules/pdf/pdf.py from-md <file.md> [--out <spec.json>] [--lang ru|en]   # the spec of a report kind from its Markdown, then check
python3 {DF}/modules/pdf/pdf.py schema                          # the schema below, short
```

Exit: 0 — built; 1 — bad spec (or a bad findings file); 2 — HTML only (no browser, the browser failed), bad arguments. Example — `example.json` (made-up data). A task artifact the role writes itself is not named `report*.md`, `summary*.md`, `findings*.md` (a runtime may refuse it to a subagent, slot `runtime.ops`); the script's own files may be.

## Spec

```json
{"title": "…", "subtitle": "…", "date": "2026-11-21", "state": "commit a1b2c3d; data as of 2026-11-20", "lang": "ru",
 "sections": [{"title": "…", "blocks": [{"type": "text", "md": "…"}]},
              {"title": "…", "landscape": true, "blocks": [{"type": "table", "columns": ["…"], "rows": [["…"]]}]}]}
```

Layout: a cover page (the stamp, the title, the subtitle, the date, the checked state, the recipients), the contents
(every section and its `#` headings, portrait and landscape alike), each section from a new page under a strong
heading (`"landscape": true` — its pages A4 landscape: for tables of 5+ columns; diagrams drawn top-down read better on
portrait pages); the running header — the stamp and the title, the footer — «N / M». A level word `[SECURITY]`…`[INFO]` in text
is a coloured pill. Navigation — «Navigation and cross-references» below. Design rules — «Look» below.

`title` and `sections` are required; `state` — the checked state (`core/principles.md#checked-state`); `lang` — `ru` (default) or `en`, the labels of the page and of the messages; `stamp` — a classification mark (e.g. «Конфиденциально») above the title and in the page margin; `recipients` — a list of who receives the document, under it; `running` — the running header (default — the stamp and the title; a long title — a short one here); `badges` — dictionaries of badge words: `{"<name>": {"<word>": "<colour>"}}`, a colour — `red`, `orange`, `yellow`, `green`, `blue`, `grey` (a traffic light: `{"light": {"красный": "red", "жёлтый": "yellow", "зелёный": "green", "не проверено": "grey"}}`); the names `level` and `claim` are built in — a spec cannot define them. A block has `type`:

| Type | Fields | Output |
|---|---|---|
| `text` | `md` | Markdown subset: `#`…`###` (→ h3…h5), paragraphs, lists `-` / `1.` nested by indent, `**bold**`, `*italic*`, `` `code` ``, fenced code, tables `\|a\|b\|` with `:--:` alignment, links `[t](https://…)` (`http(s)`, `mailto`, `#id`; a file path — text with the path), `>` quote; `{#id}` at the end of a heading — its anchor. HTML is escaped. |
| `table` | `columns` — a title or `{title, align: left\|right\|center, digits, width, badge}`; `rows` — a row is a list of cells or `{"anchor": id, "cells": […]}`; `caption`, `note` | a column of numbers is right-aligned with tabular digits; `digits` — fixed decimals; ≥ 10 000 — grouped; a text cell — inline Markdown (`code`, **bold**, an agent's `<br>` — a line break); full width, always a fixed layout (a table wider than the page would make the browser shrink every page); `width` — 1…100, % of the table; none given — by the text: each column gets its longest word (and its header's), the rest of the line goes to the columns with longer text; `badge: "level"` — `[SECURITY]`…`[INFO]` as coloured pills (a cell equal to a level is a pill in any column), `badge: "<name>"` — a word of the spec's `badges` dictionary as a coloured dot and the word (case and «ё» ignored); a non-empty cell outside the dictionary — a `check` error |
| `chart` | `kind`: `bar` \| `line` \| `stacked`; `x` — labels; `series` — `[{name, values}]` (up to 8, `null` — a gap); `title`, `y_label`, `note`; `ref` — `[{value: number \| "median", label}]` — a dashed line (the median of the first series); `highlight` — an `x` label marked in a bar chart | an inline SVG (matplotlib); colors — a fixed order, a series keeps its color |
| `diagram` | `mermaid` — the diagram text without the fence; `title`, `note` | an inline SVG by `mmdc` (mermaid-cli, optional): scripts, event handlers, `javascript:`/`data:`/http links and frames removed; no `mmdc` — the text as code and the line «diagram not rendered — mmdc not found», mmdc failed — the same with «mmdc failed»; the document is built |
| `findings` | `items` — findings, or `file` — a `.jsonl` path from the spec's folder; `caption`; a finding's `anchor` — its row's id | the schema of `tools/findings/findings.py`: level, tag, what, `file:line` (or `key`); sorted by level, then file and line; counts by level; `suppressed` — muted |
| `kv` | `items` — `[[key, value], …]` or an object; `caption` | key-value pairs on a light card; a value — inline Markdown |
| `stats` | `items` — `[{label, value, tone, note}]`, `tone` — `security`, `error`, `warning`, `info`, `good`, `neutral`; `caption` | big number tiles in a row — the card of the first page |
| `image` | `file` — a path from the spec's folder; `caption`, `alt` | a PNG, JPEG or WebP (by its first bytes) embedded as a data URI; the file must lie inside the root (`build --root <dir>`, default — the spec's folder; `..` counted), with no symbolic link from the root to it, up to 3 MB, 12 MB for all images of the document; otherwise the line «image not shown: <reason>», the document is built |
| `pagebreak` | — | a new page |

## <a id="claims"></a>Unchecked and inexact statements

A spec is a document for people (`core/principles.md#checked-only`); `check` (and `build`) require:
- **The section** «Unverified and inexact» (`Не проверено и неточно`): a top section titled so, or a `#` heading of a text block with that title. No section — `sections: no section «…»`; nothing to say — the section holds one line «—». The section is read by `tools/guard/claims.py`, the same reader as the result check.
- **Marks only in the section.** A mark `[unverified]`, `[estimate]`, `[assumption]`, `[depends on prod]` (a Russian form too, any case) in a text, a cell or any other string outside the section — an error with the block path. The page draws a mark as a badge of the built-in dictionary (a dot and the word): unverified — grey, estimate — yellow, assumption — blue, depends on prod — orange; Markdown keeps the mark as written, the section is a `##` section.
- **No task-internal references** outside the sections «Sources» and «Appendix»: `R<n>`, `AC<n>`, `S<n>.a`, `T<n>`, `L<n>`, `Q<n>`, `I<n>`, `B-<n>`, `D-<n>`, `O-<n>`, `{TASKS}/`, a path to `.md`/`.sh`/`.py` without `:<line>`; `S<n>` — only with a «Sources» section. `file:line`, code blocks and URLs are allowed. Say it in words.

- **A report spec** (`"report": true`) — the block «How obtained» in the first part, as text lines or a `kv` block (`caption` «How obtained», keys «Sources», «Tools», «Coverage»; «Coverage» — a count, or «not measured — <reason>»). No block — `sections[0]: no block «How obtained» …`; a missing line — a finding with the line.
- **A conditional conclusion** — a table with the columns «Conclusion», «If», «Otherwise», «Question to» (a `table` block or a Markdown table in a text block): only inside the section above, every cell of every row filled; otherwise a finding with the block path (`sections[2].blocks[0].rows[1]`) or the line.
- **«Confirmation»** — a cell of that column in a Markdown table of a text block or in a conditional `table` block starts with a status of `report.base#statuses`; a free phrase («checked manually») — a finding. Other `table` blocks are not checked.
- A Markdown table row divides cells by `|` only; `\|` is text in the cell, as in `claims.cells`.

## Navigation and cross-references

- **Contents** — each entry is a link to its section (and to the main part's headings) with its page number. The numbers
  come from a second print: the first PDF's named destinations give the pages. They are not read — the contents
  without numbers and a warning.
- **Outline** (bookmarks in the viewer's sidebar) — Chrome's `--generate-pdf-document-outline` (Chrome 121+), from the
  headings: the title, the contents, the sections, the Markdown headings. An older Chrome ignores the flag: no outline,
  the PDF is built.
- **Back link** «↑ Содержание» («↑ Contents» in `en`) — on every page from the contents on, top left of the page area. It is
  a `position: fixed` element: Chrome repeats it on every printed page, landscape ones too. The contents and `main`
  keep a 6 mm top strip for it on every page (`box-decoration-break: clone`). The cover paints over it; its
  link area stays there. No contents (fewer than 2 titled sections) — no back link.
- **Anchors** — `"anchor": "<id>"` on a section, on any block, on a table row (`{"anchor": "r-R1", "cells": […]}`), on
  a finding; `{#<id>}` at the end of a Markdown heading (`## Appendix A {#app-a}`). An id: a letter, then letters,
  digits, `_` or `-`, up to 64; unique in the spec; `toc`, `s<N>`, `s<N>-<M>` — reserved by the page. `check` reports a
  bad, reserved or repeated id with its path.
- **Links** — `[text](#<id>)` in any inline Markdown: a text block, a table cell, a kv value, a note. A link to a
  missing anchor — `pdf: warning: a link to a missing anchor #<id>` on stderr at `build`; the text stays, without a
  link. Outside links `http(s)`/`mailto` stay clickable in the PDF; a link to a file path — printed as «text
  (`path`)», without a link.

```json
{"type": "table", "columns": ["#", "Риск", "Задача"],
 "rows": [{"anchor": "r-R1", "cells": ["R1", "Открытый маршрут — [находка](#f-auth)", "[T3](#t-T3)"]}]}
```

## <a id="from-md"></a>From Markdown

The source of a report kind (`report.kinds`) is its Markdown; its spec is built from it, not written by hand: `from-md <file.md>` writes `<the file's folder>/<stem>.json` (`--out` — another file) and then runs `check` on it — the errors go to stderr, exit 1 (the spec is written); no file or no level-1 heading outside a code fence — exit 1, nothing written. The spec holds `"report": true`, `"source": "<file.md>"`, `lang` (`--lang`; default `ru` if the title has Cyrillic, else `en`).
- the first `# ` heading — `title` (`{#id}` at its end dropped);
- the card (the lines under the title up to the first `##` or `#`: «Period:», «Answer:», «How obtained») — the first part, without a title, one `text` block; its lines keep their breaks on the page;
- every `## X` — a part titled X, `{#id}` — its `anchor`; its body — one `text` block, its headings two levels up (`###` → `#`, `####` → `##`, deeper `###`);
- every next `# …` heading (`# Appendix: …`, any) — one part with that title; all under it, `##` too, is its body (`##` → `#`, `###` → `##`); a path under «Appendix»/«Sources» is not a finding, under another title — it is;
- code in fences is not parsed; tables, lists and code go into `md` as they are, every non-empty line of the source is in the spec.

Spec fields: `report` — `true` for a spec of a report (`report.base`): `check` requires the block «How obtained» ([Unchecked and inexact statements](#claims)); `false` or none — an ordinary document; any other value — `report: true or false expected`. `source` — the Markdown file name from the spec's folder; `build --md <that file>` — exit 2 «the Markdown is the source of this spec — build without --md» (the Markdown is not overwritten from the spec).

The conditional conclusion and «Confirmation» — as in a spec ([Unchecked and inexact statements](#claims)): the Markdown and the spec are read by one reader, `tools/guard/claims.py`.

## Markdown

`--md <file>` writes the same spec as Markdown, masked like the page: the title (`#`), the stamp, the subtitle and the
card (date, checked state, recipients), each section (`##`), a text block's headings one level down (`#` → `###`,
`{#id}` → `<a id>`), a table as a pipe table (numbers right-aligned; a badge word — its dot first: 🔴 🟠 🟡 🟢 🔵 ⚪), a chart
as a table of its values, a diagram as a `mermaid` fence, findings as a table, `kv` and `stats` as lists, an image as a
link; an `anchor` of a section, block, table row or finding — `<a id>`, so `[t](#id)` works in the Markdown too. The PDF
and the Markdown come from one spec — they do not diverge.

## <a id="layout-check"></a>Layout check

After the print the page is laid out again in the same browser at the width of its paper (`--dump-dom`: A4 portrait or
landscape minus the side margins) — `build` warns (`pdf: warning:`, the exit stays 0):
- a block wider than its page, or inside it a table cell, a tile, code wider than its box — with the block path
  (`sections[0].blocks[2]: a tile wider than its box by 12 mm: «…»`): a long unbreakable value, a badge in a narrow
  column; fix — a wider column (`width`), a shorter value, a landscape section;
- the running header longer than its margin — it wraps and leaves the page: a shorter `running`.
No browser — not checked (the PDF is not built either). `check` sees the spec only; a warning of the layout check — fixed
before the document is handed in.

## <a id="look"></a>Look

- **Cover and contents** — the cover page: the stamp, the title, the subject, the date, the checked state, the
  recipients; then the contents of the sections and their headings. Why: the reader sees what it is and jumps to their part.
- **Each part from a new page** under a strong heading; the running header — the stamp and the title (or `running`),
  the footer — «N / M».
- **One accent colour** for headings and links; colour otherwise only carries meaning: level pills (`[SECURITY]` dark
  red, `[ERROR]` orange, `[WARNING]` amber, `[INFO]` grey), badge words (a dot and the word — readable in grey print),
  tiles. Bad: coloured headings, tables and text at once — nothing stands out.
- **Numbers that matter — tiles** (`stats`), not a sentence; each tile says what it counts (`label`, `note`).
- **Tables** — a light header, hairlines, zebra rows, compact padding; a long-text table gets column widths so the text
  wraps inside the page; paths break at `/` and `.`, not inside a word; 5+ columns — a landscape section.
- **Type** — a sans-serif body 9.5–10 pt, line height ~1.5, a serif for the title and part headings; system fonts only
  (the document loads nothing); code — monospace, smaller.

## Rules of the render

- **Secrets.** Every string of the spec and of a findings file goes through `redact` of `tools/guard/leaks.py` (`core/principles.md#results-masked`). It uses the leak scanner's patterns. A secret of 16+ characters — its first 4 and `…`, shorter — `…`. stdout gives the count.
- **Personal data** is not masked here: a document about people names them on purpose. The author decides what goes in (`core/principles.md`, «live-data»).
- **No network.** CSS and SVG are inline; the page forbids loading anything (Content-Security-Policy). The PDF is printed locally, the HTML is not sent anywhere.
- **Print:**
  - A4, margins 13 mm top (and the 6 mm strip of the back link), 18 mm bottom, 16 mm left and right;
  - the page number «N / M» and the running header — in the page margin, CSS `@page` margin boxes (Chrome 131+); the browser's own header and footer are off;
  - a section with `landscape` — the named page `landscape` (`@page landscape`, A4 landscape); the running header and
    «N / M» — on every page;
  - words in table cells are hyphenated by the page language (`hyphens: auto`);
  - a table row and a chart do not break across pages; a table header repeats; a heading does not stay at the bottom of a page;
  - fonts — the system sans-serif stack with Cyrillic: `system-ui`, Segoe UI, Roboto, Helvetica, Arial, Noto Sans, Liberation Sans, DejaVu Sans.
- **No matplotlib** — the line «график не построен: нет matplotlib» in place of each chart; the document is built.
- **No mmdc** — install `npm install -g @mermaid-js/mermaid-cli`; it renders locally in its own headless browser.

## Browser

Search order:

1. `JDI_CHROME` — a path to the browser. Set — nothing else is tried.
2. Standard install paths of Chrome, Chromium, Edge: macOS `/Applications`, `~/Applications`; Linux `/usr/bin`, `/snap/bin`; Windows `%PROGRAMFILES%`, `%LOCALAPPDATA%`.
3. The names `google-chrome`, `chromium`, `chromium-browser`, `chrome`, `msedge` in PATH.
4. Playwright's browsers: `PLAYWRIGHT_BROWSERS_PATH`, `~/Library/Caches/ms-playwright`, `~/.cache/ms-playwright`, `%LOCALAPPDATA%\ms-playwright`. The headless shell comes first, the newest build first.

The run: a temporary profile; no extensions, sync or background network; a 120 s limit. A complete PDF ends the run.

No browser — `<name>.html` stays, the line «PDF не собран: нет Chrome/Chromium — укажите путь в JDI_CHROME или установите Chrome/Chromium», exit 2. The browser failed or hit the limit — the same with the reason. Install: Chrome or Chromium from the system's packages, or `npx playwright install chromium-headless-shell`.
