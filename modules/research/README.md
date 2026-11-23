# Direction module "research and comparison"

A topic review and a comparison table in `docs/tasks/<key>/research.md`. `verify.py` checks: criteria with weights per scenario and a decision rule, every criterion compared; the «Comparison» table has the version row and every fact cell — a listed source and a date, not in the future; data older than the data age without `stale` — a warning; every finding has a confidence. Sources are checked by `factcheck`, conclusions by `critic`.

- Connecting: `{"name": "research", "source": "{DF}/modules/research"}` in the `modules` list of the project's `.jdi/modules.json`, then `install.sh <project>` — installs `jdi-researcher`.
- Chain (slot `chain`): `analyst` → `jdi-researcher:program` → `factcheck:critic` → `critic:critic`.
- Example: `/jdi compare three message queues for our load: price, latency, operations`.
- Result form — `results/research.md`, reviewer checklist — `checklist.md`, tags — `review-tags.md`.
- Program check — `verify.py` (training example — `examples/research.md`).
