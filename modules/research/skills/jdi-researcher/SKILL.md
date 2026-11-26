---
name: jdi-researcher
description: "JDI researcher (research module): requirements → docs/tasks/<key>/research.md per the direction form"
trigger: /jdi-researcher
---

# /jdi-researcher

`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop.

## Step 1 — Rules

Direction checklist (slot `checklist`), tags (slot `review.tags`), result form (slot `research.result`) — slot table from the brief; without a brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Also `{DF}/core/principles.md`: «Gaps and disputes», «Honest result». The project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»).

## Step 2 — Source

`docs/tasks/<key>/requirements.md` and `answers.md`; without them — the user's task text. What is missing — a question in the result, not an invention.

## Step 3 — Result

- Criteria first — from the requirements: measure, must-haves, a weight per scenario, the decision rule (section «Criteria»); a criterion without a measure — clarify it or ask in the result.
- Sources — primary (documentation, release notes, study), each with the data date (release, publication — not the check date) and its kind; the list — section «Sources».
- Comparison: the row «version compared»; measurements — only under the same conditions (checklist `#benchmark`), the «Conditions» line.
- A fact cell — `value [S<n>, YYYY-MM]`; not found — "—" and a line under the table, not an estimate without a source.
- A snapshot of each source — in `docs/tasks/<key>/sources/S<n>.md`; write only from snapshots (`{DF}/approaches/process/sources.md`, `#snapshots`; brief "Web: no" — `#no-web`).
- Findings — a recommendation per scenario by the decision rule, with the conditions it holds for and a confidence with the reason; «Answer» line on top.

## Step 4 — Check

`python3 {DF}/tools/selfcheck/selfcheck.py <project root> --task <key> --base <base from the brief> --full` (the module's `verify.commands`; `warning:` lines — fix or mark `stale`; the role-finish gate holds you until it is green) — fix red until green. Then go through the checklist yourself.

## Step 5 — Result

Per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator»: what was written (files), how it was checked, questions, what was not done.
