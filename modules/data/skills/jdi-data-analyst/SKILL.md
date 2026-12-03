---
name: jdi-data-analyst
description: "JDI data analyst (data module): requirements → {TASKS}/<key>/data-analysis.md per the direction form"
trigger: /jdi-data-analyst
---

# /jdi-data-analyst

`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 1 — Rules

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Direction checklist (slot `checklist`), tags (slot `review.tags`), result form (slot `data.result`) — slot table from the brief; without a brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Also `{DF}/core/principles.md`: «Gaps and disputes», «Honest result». The project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»).

## Step 2 — Source

`{TASKS}/<key>/requirements.md` and `answers.md`; without them — the user's task text. What is missing — a question in the result, not an invention.

## Step 3 — Result

- Question, period and sample — from the requirements; not named — a question in the result, not a silent assumption.
- A script per metric or metric group — `{TASKS}/<key>/analysis/*.py` or `*.sh` (SQL — inside a wrapper); prints lines `<metric>: <value>` with the same names as in the report; runs from its own directory.
- Data access — read only: writes, deletes, DB schema — `{DF}/core/principles.md`, «Database actions».
- Report `{TASKS}/<key>/data-analysis.md` — per the slot `data.result` form: answer, so what and confidence first; period (incomplete — "partial"), sample, metric definitions, metrics, reconciliation checks, findings referencing the metrics (a group or period difference — with its interval), limitations.
- Team delivery reports from a task tracker (velocity, sprint scope, burndown, flow, quality, people comparison) — definitions and rules of `{DF}/modules/data/agile-reports.md`; data — the tracker module's snapshot (slot `structure` of the chain).
- Personal data — e-mails and phones never in the report or script output; names — only when the user asked to compare named people (recorded in the requirements), otherwise top-N — by pseudonymous ID.

## Step 4 — Check

`python3 {DF}/tools/selfcheck/selfcheck.py <project root> --task <key> --base <base from the brief> --full` (the module's `verify.commands`; the role-finish gate holds you until it is green) — fix red until green. Then go through the checklist yourself.

## Step 5 — Result

Per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator»: what was written (files), how it was checked, questions, what was not done.
