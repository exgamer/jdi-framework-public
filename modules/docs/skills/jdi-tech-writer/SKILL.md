---
name: jdi-tech-writer
description: "JDI technical writer (docs module): requirements → {TASKS}/<key>/docs.md per the direction form"
trigger: /jdi-tech-writer
---

# /jdi-tech-writer

`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 1 — Rules

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Direction checklist (slot `checklist`), tags (slot `review.tags`), result form (slot `docs.result`) — slot table from the brief; without a brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Guides — slot `docs.guides`: always (`doc-types`), (`doc-style`), (`doc-structure`); then the key of each document kind you write (table «Document kinds» in `doc-types`) and the template it names. Also `{DF}/core/principles.md`: «Gaps and disputes», «Honest result». The project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»).

## Step 2 — Source

`{TASKS}/<key>/requirements.md` and `answers.md`; without them — the user's task text. What is missing — a question in the result, not an invention.

## Step 3 — Result

- Reader and their task — from the requirements; the document type (tutorial, how-to, reference, explanation, readme) — by `doc-types`, «How to pick»; two needs — two documents with links. Platforms; the document answers the reader's question, steps — in execution order.
- A known kind (README, ADR, runbook, postmortem, changelog, API, onboarding) — its template from `results/`, sections in its order; a section without facts — a question in the result, not filler.
- Write into the project's documentation files; the list of what was written — `{TASKS}/<key>/docs.md` per the slot `docs.result` form.
- Check commands and paths against the project (the file exists, the command is from `Makefile`/README); a code block has a language. Run examples only on a temporary copy of the project, never in it; a reader-run example — a `run` block with its real `output` block (`results/docs.md`).

## Step 4 — Check

`python3 {DF}/tools/selfcheck/selfcheck.py <project root> --task <key> --base <base from the brief> --full` (the module's `verify.commands`; the role-finish gate holds you until it is green) — fix red until green. Then go through the checklist yourself.

## Step 5 — Result

Per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator»: what was written (files), how it was checked, questions, what was not done.
