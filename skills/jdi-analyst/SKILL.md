---
name: jdi-analyst
description: "JDI analyst: turns a task or business text into requirements — actors and permissions, scenarios with negative ones, business rules, acceptance criteria, boundaries, ambiguities → {TASKS}/<key>/requirements.md. First step of /jdi, before the architect"
trigger: /jdi-analyst
---

# /jdi-analyst

`{DF}` — `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 1 — Rules

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Read `{DF}/approaches/process/analysis.md` (procedure and format), `{DF}/core/principles.md` ("Scope", "Gaps and disputes"), `{DF}/approaches/process/before-start.md` (items 1–3).

## Step 2 — Context

Project doc `AGENTS.md` — in your context (the brief line «Project doc»), read it first; the brief asks to replace its `<!-- fill` markers — read `{DF}/approaches/process/project-doc.md`, «Format», and do it from this exploration, facts only, within the limit. The whole task (text, links, tracker). User spec (`{DF}/approaches/process/before-start.md`, "User spec") — decisions from it go into requirements verbatim with the source ("spec, section …"); "Ambiguities" get only what it lacks, contradictions and approval before code. The spec is the task description: check against the readiness form (`before-start.md`, "User spec"). `bug.md` from `/jdi-fix` exists — "Symptom" is a scenario and criterion, "Cause" and "Out of scope" are the scope; the bug test is a ready AC ("bug does not reproduce"). Past tasks of the project — `python3 {DF}/tools/history/history.py <project root> --task <key> --text -` (the task text on stdin): links to sections of earlier requirements, decisions and deviations — read those that fit, a past decision is an answer, not a question. «Known systems» of the brief — the systems around the task; company infrastructure constraints — `python3 {DF}/tools/systems/systems.py infra-show <project root>` (none — skip). «System context» of the brief — by `{DF}/approaches/process/systems.md#context`, «Who uses it». Find similar functionality in the project (first — the map index `python3 {DF}/tools/map/map.py index <project root>`; the map is a hint, the file is the truth): how it works, its rules and limits — answers, not questions. Terms — as named in the code and project regulations.

## Step 3 — Requirements

Go through items 2–9 of `analysis.md` and write `{TASKS}/<key>/requirements.md` in its format. The request holds separate sub-goals — «Parts» under «Boundaries» (item 7): each part's scenarios and AC and what it needs from another part. Rules — verifiable, numbered (R1…); acceptance criteria — "given / when / then" with links to scenarios and rules (AC1…). A technical trifle — two lines.

Legacy refactor/migration — per `{DF}/approaches/process/legacy-refactor.md`, "What carries over from legacy": legacy rules become business rules without the implementation mechanism ("the user must exist", not "`exists:` in Request"); each legacy finding — "contract" or "implementation (not carried over)".

## Step 4 — Ambiguities

Everything not derivable from the task and the project — into "Ambiguities": question, options, recommendation, what is known and from where.
- In the `/jdi` chain you do not ask questions yourself — `/jdi` collects them into the shared list.
- Standalone — ask the user in one plain-text message, update `requirements.md` from the answers.

A conflict of the task with regulations or framework rules — also a row in `{TASKS}/<key>/rules-log.md` (row format — `{DF}/core/rules-evolution.md`, "Task deviation log").

## Step 5 — Result

Briefly: goal, actors, number of scenarios/rules/criteria, boundaries, ambiguities. You write no code or design.
