# Direction module "data analysis"

Analysis scripts in `docs/tasks/<key>/analysis/` and the report `docs/tasks/<key>/data-analysis.md` with a "metric → value → script" table. `verify.py` runs each script of the metrics and reconciliation tables and matches its output with the report numbers; checks the answer-first lines, period (partial marked), sample, metric definitions, numbers in findings against the tables, no e-mails or phones.

- Connecting: `{"name": "data", "source": "{DF}/modules/data"}` in the `modules` list of the project's `.jdi/modules.json`, then `install.sh <project>` — installs `jdi-data-analyst`.
- Chain (slot `chain`): `analyst` → `jdi-data-analyst:program` → `critic:critic`.
- Example: `/jdi why did payment conversion drop in October: by channel, compare with September`.
- Result form — `results/data-analysis.md`, reviewer checklist — `checklist.md`, tags — `review-tags.md`.
- Team delivery reports (Scrum, Kanban, people comparison) — `agile-reports.md`; the data source — a tracker stack on this direction (Jira — module `jira-reports`, connected in the list instead of `data`; it brings the tracker module `jira`).
- Program check — `verify.py` (training example — `examples/data-analysis.md` and `examples/analysis/orders.py`).
