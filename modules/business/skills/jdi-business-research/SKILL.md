---
name: jdi-business-research
description: "Business data researcher (business module): task requirements → sources, market, competitor and unit economics tables and a report in {TASKS}/<key>/ per the direction forms; calculations match verify.py"
trigger: /jdi-business-research
---

# /jdi-business-research

`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 1 — Rules and task

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Slot table — from the brief; without a brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Read the checklist (slot `checklist`), result forms (slot `business.results`, `README.md` and the templates the task needs), sources (slot `business.sources`) and `{DF}/approaches/process/sources.md`; from the task — `{TASKS}/<key>/requirements.md`: questions, scope, data age.

## Step 2 — Sources and tables

Data for the requirements' questions → list `{TASKS}/<key>/sources.md`, tables `market.md` (with TAM/SAM/SOM top-down and bottom-up), `competitors.md` (positioning, shares of the market total), `unit-economics.md` (the subscription or physical point form — by the business; scenarios and sensitivity) — those the task needs, per the slot `business.results` forms: every figure has a source `id` and a date, an estimate without a source — assumption `A<n>`, totals and calculations — `calc`. Not found — "no data" under the table, never a figure without a source; older than the threshold but the latest — `stale: <reason>`, not dropped. Two sources disagree — core `sources.md`, `#disagree`. A snapshot of each source — in `{TASKS}/<key>/sources/S<n>.md`; write only from snapshots (`{DF}/approaches/process/sources.md`, `#snapshots`; brief "Web: no" — `#no-web`).

## Step 3 — Report

`{TASKS}/<key>/conclusions.md` per the template: period, geography, currency; the answer (go, no-go, conditions); findings — from the tables, with a table reference and confidence; assumptions; alternative explanations of the main findings; recommendations — from the findings; key risks; next steps to validate in the field; what is missing.

## Step 4 — Program check

`python3 {DF}/tools/selfcheck/selfcheck.py <project root> --task <key> --base <base from the brief> --full` (the module's `verify.commands`; `warning:` lines — fix or mark `stale`; the role-finish gate holds you until it is green) — fix red until green.

## Step 5 — Result

Number of tables and sources, `selfcheck.py` result, assumptions and "no data" — per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator».
