# business

Direction module "business analysis" (`kind: "direction"`, `core/modules.md`, «Direction module»): market and competitors, unit economics, conclusions, recommendations. Figures have sources and dates, a program recounts calculations, the fact-checker checks facts, the critic — conclusions. No code.

## What it does

- Answers a business question with tables and a report in `docs/tasks/<key>/`: sources, market by segment and growth, TAM/SAM/SOM top-down and bottom-up, competitor positioning and shares of the market, unit economics (subscription — LTV/CAC; physical point — capex, break-even, capex payback with ramp-up) with scenarios and sensitivity, the answer, findings with confidence, assumptions, alternatives, recommendations, risks, next steps.
- Task chain (slot `chain`): core analyst (goal, questions, scope, criteria) → `jdi-business-research` (data collection and tables; verified by program) → core fact-checker `factcheck` (sources and dates; verified by critic) → core critic `critic` (conclusions, assumptions, alternatives; verified by critic) → core reviewer.

## Contents

- `checklist.md` — reviewer checklist (slot `checklist`), `review-tags.md` — direction tags (slot `review.tags`); shared source and conclusion tags are in the core.
- `results/` — result forms (own slot `business.results`): `README.md` — files and columns the program computes by; templates `sources.md`, `market.md`, `competitors.md`, `unit-economics.md`, `unit-economics-point.md`, `conclusions.md`.
- `sources.md` — source rules (own slot `business.sources`): allowed sources, the task source list, date format, age threshold.
- `verify.py` — program check (slots `verify.commands`, `verify.failures`): `python3 verify.py <project root> <key>` — recount (shares, growth, sizing, unit economics, scenarios, sensitivity), sources, dates (stale — a `warning:` line), units, report scope; output `file:line: …`; no tables — exit 2.
- `skills/jdi-business-research/SKILL.md`, `agents/jdi-business-research.md` — own role (slot `roles`).
- `examples/` — a whole training task on fictional data, `examples/docs/tasks/LUNCH-1/`: `examples/docs/tasks/LUNCH-1/requirements.md`, `examples/docs/tasks/LUNCH-1/sources.md`, `examples/docs/tasks/LUNCH-1/market.md`, `examples/docs/tasks/LUNCH-1/competitors.md`, `examples/docs/tasks/LUNCH-1/unit-economics.md`, `examples/docs/tasks/LUNCH-1/conclusions.md`, `examples/docs/tasks/LUNCH-1/factcheck.md`, `examples/docs/tasks/LUNCH-1/critique.md`.

## How to connect

1. In the project's `.jdi/modules.json` (no stack module — the "no stack module" table, `core/contract.md`):
   ```json
   {"modules": [{"name": "business", "source": "{DF}/modules/business"}]}
   ```
2. `install.sh <project>` — installs core roles and `jdi-business-research`.
3. Request: `/jdi analyze the office lunch delivery market in Almaty for 2025–2026: size, competitors, will the launch pay off`.
