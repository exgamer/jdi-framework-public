# Direction module "documentation"

Project documents (guide, regulation, reference, README, ADR, runbook, postmortem, changelog, API reference, onboarding) and the list of what was written in `docs/tasks/<key>/docs.md`. `verify.py` checks the list (document type, platforms) and the listed files: relative links and anchors, external URL format, code block language, paths from the text, README sections, heading levels, empty sections, leftover `TODO`, image alt text, vague link text; `run` examples run on a temporary copy and match their `output` blocks.

- Connecting: `{"name": "docs", "source": "{DF}/modules/docs"}` in the `modules` list of the project's `.jdi/modules.json`, then `install.sh <project>` — installs `jdi-tech-writer`.
- Chain (slot `chain`): `analyst` → `jdi-tech-writer:program` → `critic:critic`.
- Example: `/jdi service deployment guide for the on-call engineer: steps, rollback, whom to contact`.
- Guides — slot `docs.guides` (`guides/`, keys `doc-*`: types and how to pick, style, structure, README, API, ADR, runbook and postmortem, changelog and release notes, onboarding, diagrams, docs as code, accessibility and localization; `doc-report` — a pointer: a report for people is not a documentation type, its base — module `report`, the document — module `pdf`); templates of document kinds — `results/<kind>.md`.
- Result form — `results/docs.md`, reviewer checklist — `checklist.md`, tags — `review-tags.md`.
- Program check — `verify.py` (training example — `examples/docs.md` and `examples/guide.md`).
