# report

Tool module (`kind: "tool"`, `core/modules.md`, «Tool module»): the base of any report for people — on top of module `pdf`, which builds the document. Report kinds build on it and keep their own parts in their modules: an assessment with findings (`audit`), an analysis that answers a question and a periodic report with metrics (`data`).

- Connecting: installed in every project (`"always": true`, `core/modules.md`), together with `pdf`; not written into `.jdi/modules.json`, not chosen in the installer.
- Slot `report.base` — `base.md`: layers, the main part in order, numbers, the traffic light, language and limits, the block «How obtained», the section «Unverified and inexact» (the conditional conclusion, the status dictionary), the result (a spec built by slot `pdf.render`, its Markdown).
- Slot `report.kinds` — declared here, filled by the module of each report kind: file names `<kind>.md` in the task folder; such a file needs that section and a spec `<stem>.json` next to it, the result gate checks it (`tools/guard/result.py`). The file holds the block «How obtained» in its card; the spec is built from the Markdown by slot `pdf.render` (`from-md`), not by hand.

Lint: none — the module adds no code rules.
