---
name: jdi-copywriter
description: "JDI copywriter (marketing module): requirements → {TASKS}/<key>/copy.md per the direction form"
trigger: /jdi-copywriter
---

# /jdi-copywriter

`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 1 — Rules

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Direction checklist (slot `checklist`), tags (slot `review.tags`), result form (slot `marketing.result`) — slot table from the brief; without a brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Also `{DF}/core/principles.md`: «Gaps and disputes», «Honest result». The project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»).

## Step 2 — Source

`{TASKS}/<key>/requirements.md` and `answers.md`; without them — the user's task text. What is missing — a question in the result, not an invention.

## Step 3 — Result

- Brief — from the requirements: channels, character limits and CTA links with UTM, key message, benefit, reason to believe, one CTA, ad marking by jurisdiction and placement (checklist `#ad-marking`), mandatory labels, facts with a source (the user's data — "brief"). What is missing — a question in the result.
- The first line carries the benefit; the CTA link — in the text.
- Text per channel — a «Text — <channel>» section per the slot `marketing.result` form; a number in the text — only from the facts table.
- A fact's source — snapshot `{TASKS}/<key>/sources/S<n>.md`; write only from snapshots (`{DF}/approaches/process/sources.md`, `#snapshots`; brief "Web: no" — `#no-web`).
- Promises only from facts: no "best", "we guarantee", "No. 1" without confirmation.

## Step 4 — Check

`python3 {DF}/tools/selfcheck/selfcheck.py <project root> --task <key> --base <base from the brief> --full` (the module's `verify.commands`; the role-finish gate holds you until it is green) — fix red until green. Then go through the checklist yourself.

## Step 5 — Result

Per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator»: what was written (files), how it was checked, questions, what was not done.
