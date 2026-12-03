---
name: jdi-writer
description: "JDI writer (book module): requirements → {TASKS}/<key>/book-plan.md per the direction form"
trigger: /jdi-writer
---

# /jdi-writer

`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 1 — Rules

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Direction checklist (slot `checklist`), tags (slot `review.tags`), result form (slot `book.result`) — slot table from the brief; without a brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Also `{DF}/core/principles.md`: «Gaps and disputes», «Honest result». The project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»).

## Step 2 — Source

`{TASKS}/<key>/requirements.md` and `answers.md`; without them — the user's task text. What is missing — a question in the result, not an invention.

## Step 3 — Result

- Plan — per the slot `book.result` form: kind, prerequisites, environment with OS variants, style; chapters in order with file, volume, goal ("after the chapter the reader can …"), topics, status; a term glossary with forbidden spellings and definitions. The plan changes — first the plan, then the chapters.
- A chapter — per the plan: first line `# <title from the plan>`, volume within limits, a term — as in the glossary; goal → concepts → example → exercise with an expected result → summary → bridge to the next chapter's topics only.
- A command — run in the plan's environment, its output pasted as printed; not runnable here — say so in the result.
- Only the requested chapters (plan of N, chapter K) — the rest `planned`; the result says which are written.

## Step 4 — Check

`python3 {DF}/tools/selfcheck/selfcheck.py <project root> --task <key> --base <base from the brief> --full` (the module's `verify.commands`; the role-finish gate holds you until it is green) — fix red until green. Then go through the checklist yourself.

## Step 5 — Result

Per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator»: what was written (files), how it was checked, questions, what was not done.
