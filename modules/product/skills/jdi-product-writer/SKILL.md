---
name: jdi-product-writer
description: "JDI product document writer (product module): requirements → {TASKS}/<key>/<form>.md per the direction forms"
trigger: /jdi-product-writer
---

# /jdi-product-writer

`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 1 — Rules

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Direction checklist (slot `checklist`), tags (slot `review.tags`), result forms (slot `product.results`) — slot table from the brief; without a brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Also `{DF}/core/principles.md`: «Gaps and disputes», «Honest result». The project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»).

## Step 2 — Source

`{TASKS}/<key>/requirements.md` and `answers.md`; without them — the user's task text. What is missing — a question in the result, not an invention.

## Step 3 — Result

- Form — per the request (slot `product.results`, `README.md`: file → template); unclear — PRD, a question in the result. Write only the requested form.
- PRD: problem with evidence and why now; goals (`G<n>`) with metric, baseline, target, window; guardrails, analytics events per goal metric, UX states, non-functional, risks, open questions; «Out of scope»; stories — "who wants what, to what end", goal reference, priority, acceptance criteria — testable conditions (a number, a state, a system response), not "convenient" or "fast".
- Priority — MoSCoW by value for the goal and cost; disputed — a question in the result, not silently.
- A threshold or number not in the requirements, answers or spec — `(proposed)` and an open question, never silently. A story (`task.md`) — one story; research — a separate task in Dependencies.
- Story (`task.md`) — no technical decisions; they go to technical tasks (`tech-task.md`). A technical task — «Code» of Context by slot `task.context` of the development chain table (another table of the same `slots.py` output); no table fills it — from the requirements or `none`.
- Slot `org.tracker` filled — titles, issue types, links and fields by it.
- Estimate — a model proposal, the team estimates; what the source lacks (owner, due date, dependency status) — "not ready" or a question, not an invention.

## Step 4 — Check

`python3 {DF}/tools/selfcheck/selfcheck.py <project root> --task <key> --base <base from the brief> --full` (the module's `verify.commands`; the role-finish gate holds you until it is green) — fix red until green. Then go through the checklist yourself.

## Step 5 — Result

Per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator»: what was written (files), how it was checked, questions, what was not done.
