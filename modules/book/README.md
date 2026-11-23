# Direction module "book and course"

Plan `docs/tasks/<key>/book-plan.md` (kind, prerequisites, environment, style; chapters with file, word count, goal, topics, status; glossary) and chapters in project files. `verify.py` checks: the plan lines and chapter goals and topics, a written chapter in place (file, heading as in the plan), volume within the plan («~N» — ±20 %), a course chapter's exercise with an expected result, no forbidden spellings of glossary terms; `planned` chapters — numbering only. Plot, structure and consistent style are checked by `critic`.

- Connecting: `{"name": "book", "source": "{DF}/modules/book"}` in the `modules` list of the project's `.jdi/modules.json`, then `install.sh <project>` — installs `jdi-writer`.
- Chain (slot `chain`): `analyst` → `jdi-writer:program` → `critic:critic`.
- Example: `/jdi course "SQL for analysts" of 6 chapters, 1500–2500 words each, a term glossary`.
- Result form — `results/book-plan.md`, reviewer checklist — `checklist.md`, tags — `review-tags.md`.
- Program check — `verify.py` (training example — `examples/book-plan.md` and `examples/chapter.md`).
