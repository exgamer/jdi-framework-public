# report

Tool module (`kind: "tool"`, `core/modules.md`, «Tool module»): the base of any report for people — on top of module `pdf`, which builds the document. Report kinds build on it and keep their own parts in their modules: an assessment with findings (`audit`), an analysis that answers a question and a periodic report with metrics (`data`).

- Connecting: `{"name": "report", "source": "{DF}/modules/report"}` in the project's `.jdi/modules.json` (or the installer, `--extras report`), then `install.sh <project>`; a module with `report` in `requires` brings it, and `pdf` with it.
- Slot `report.base` — `base.md`: layers, the main part in order, numbers, the traffic light, language and limits, the result (a spec built by slot `pdf.render`, its Markdown).

Lint: none — the module adds no code rules.
