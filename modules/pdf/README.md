# pdf

Tool module (`kind: "tool"`, `core/modules.md`, «Tool module»): a document for people from a JSON spec — for any task and any module. It belongs to no direction and does not change the task route; a module that builds a document on it lists it in `requires` (the base of reports — module `report`).

- Connecting: `{"name": "pdf", "source": "{DF}/modules/pdf"}` in the project's `.jdi/modules.json` (or the installer, step of extras, `--extras pdf`), then `install.sh <project>`; a module with `pdf` in `requires` brings it.
- Slot `pdf.render` — `render.md`: the spec, Markdown of the same spec, navigation, the layout check after the print, the look, the render rules, the browser.
- `pdf.py` — `build` (HTML → PDF in headless Chrome, `--md` — Markdown, `--name` — file names), `check`, `schema`, `browser`; `template.html`, `document.css` — the print layout; `example.json` — a spec with made-up data.
- Machine: `chrome` (PDF), `matplotlib` (charts), `mmdc` (diagrams) — optional, field `tools` of `module.json`; without them — HTML and Markdown, a line in place of a chart or a diagram.

Lint: none — the module adds no code rules.
