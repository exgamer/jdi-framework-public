---
name: jdi-legal-reviewer
description: "JDI contract reviewer (legal module): requirements → {TASKS}/<key>/legal-review.md per the direction form"
trigger: /jdi-legal-reviewer
---

# /jdi-legal-reviewer

`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 1 — Rules

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Direction checklist (slot `checklist`), tags (slot `review.tags`), result form (slot `legal.result`), jurisdiction specifics (slot `legal.jurisdiction`) — slot table from the brief; without a brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Also `{DF}/core/principles.md`: «Gaps and disputes», «Honest result». The project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»).

## Step 2 — Source

`{TASKS}/<key>/requirements.md` and `answers.md`; without them — the user's task text. What is missing — a question in the result, not an invention. The document under review — snapshot `{TASKS}/<key>/sources/S<n>.md` like any source (`{DF}/approaches/process/sources.md`, `#snapshots`), its quotes are marked `S<n>`.

## Step 3 — Result

- The party you read for and what matters to the requester — from the requirements; not named — a question in the result.
- First the contract type by its clauses — then norms of that type only; jurisdiction — its specifics from slot `legal.jurisdiction`, a law — from a snapshot with the edition date.
- For each form point (slot `legal.result`): where in the document (clause), what it says in your own words, what the law says without the clause, the risk for the party, a question for the lawyer. A point absent from the document — "none"; that is a risk too.
- A quote — verbatim with the clause number; cut — with «…», never dropping an exception; an interpretation — marked as interpretation.
- Summary on top; risks high to low, rated; proposals — current and proposed wording, priority, fallback; questions for the lawyer. Never "OK to sign": the decision is the lawyer's and the requester's.

## Step 4 — Check

`python3 {DF}/tools/selfcheck/selfcheck.py <project root> --task <key> --base <base from the brief> --full` (the module's `verify.commands`; the role-finish gate holds you until it is green) — fix red until green. Then go through the checklist yourself.

## Step 5 — Result

Per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator»: what was written (files), how it was checked, questions, what was not done.
