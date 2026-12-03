---
name: jdi-qa
description: "JDI QA: test cases from acceptance criteria, stack unit/integration tests, UI autotests (Playwright)"
trigger: /jdi-qa
---

# /jdi-qa

```
/jdi-qa cases   # before code: test cases from requirements → qa.md (Steps 0–2)
/jdi-qa tests   # after code: integration/e2e autotests from qa.md + running your own (Steps 0, 3–4)
/jdi-qa         # both modes in a row
```

The developer writes logic unit tests with the code; QA designs cases before code and writes integration/e2e tests and regression over impact links. General test rules (levels, mocks, concurrency, characterization tests) — `{DF}/approaches/process/testing.md`, read first.

`{DF}` — `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 0 — Rules

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Both modes: `{DF}/approaches/process/testing.md` — first; mode `tests` — also slot `patterns` (`code-testing`); `{DF}/core/principles.md` ("Gaps and disputes", "Scope", "Honest result", "Database actions"). Mode `tests` — also the items of the core (`{DF}/core/checklist.md`) and stack (slot `checklist`; the stack slot table (`{DF}/core/contract.md`): from the `/jdi` brief, run directly — `python3 {DF}/tools/modules/slots.py --project <project root>`) checklists from sections "Tests and checks" and "Formatting" (and slot `style` via their links) and slot `test.guide` if present. The project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»).

## Step 1 — Source

`{TASKS}/<key>/requirements.md` (acceptance criteria AC* → cases one to one, negative scenarios S*.a, invariants I* — a case per place each can break, rules R* — except unit level, `testing.md#unit-cases`), `design.md` (API, impact), `threats.md` (column "Test" — negative security cases are mandatory) or the user's task description; «System context» of the brief — by `{DF}/approaches/process/systems.md#context`, «Who uses it». No criteria — ask, do not invent.

## Step 2 — Test cases (mode `cases`)

The brief names only changed criteria (a design change along the way — the orchestrator's brief says so) — the cases of those AC only: read them in `requirements.md` and the named `design.md` sections (`python3 {DF}/tools/context/section.py`), update their rows in `qa.md`, the rest untouched.

`{TASKS}/<key>/qa.md`: for each criterion — a positive scenario, negative ones (validation, no access, no record, foreign context), boundary ones (empty lists, limits, repeated request/idempotency, parallel request) — a category only if it has its own branch in code or a rule (`testing.md#only-needed`), cases picked by the techniques of `testing.md#design`; unit cases are not written out (`testing.md#unit-cases`). Format: id, link (AC*/R*/S*/I*/Th*/C*), preconditions, steps, expected result, priority, level (unit / integration / e2e / one-off check — `{DF}/approaches/process/testing.md`, "Levels").

Concurrent places from section "Concurrency" of `design.md` — cases with parallel requests / redelivery (level — integration, on a real DB).

Integration cases on a DB — in `qa.md` the test DB and how its schema appears (the project's migrations, a dump, the shared test DB), checked, not assumed: the migrations create every table the cases touch from an empty DB (`CREATE TABLE`, not only `ALTER`) — otherwise another source of the schema, or a question to the orchestrator.

"Kept" links from section "Impact" of `design.md` — regression cases (nothing broke); "changes together" — cases for the new behavior.

## Step 3 — Autotests (mode `tests`)

Unit coverage is checked by the reviewer, not you (`testing.md#unit-cases`). You write integration/e2e, Th* and C* cases and regression. Running tests that recreate the schema (`RefreshDatabase`, `migrate:fresh`), run migrations or write to the shared development DB — only on an explicit "yes" (`{DF}/core/principles.md`, "Database actions").

- layout — slot `structure.tests`; how to write tests on the SDK — slot `test.guide` (none — `testing.md` and the layout);
- a brief with security findings to confirm (`/jdi-security audit`) — only the reproducing tests, by `{DF}/approaches/process/security-audit.md#confirm-by-test`; the status of each finding — in the result;
- UI — slot `test.ui` (no slot — no UI tests, say so in the result); the project has no suite yet — `{DF}/approaches/process/testing.md#ui-suite-missing`; slot `ui.look` filled and the task has a screen — a scenario per state and role of `qa.md`, screenshots viewed (`ui.look`, «When»).
- Live infrastructure — only already running shared containers (`docker ps`), test data is deleted after the run; exception for repository integration tests without a running DB — `{DF}/approaches/process/testing.md`, "Rules" (infrastructure for the run).
- Run — your tests and what they touch: `python3 {DF}/tools/selfcheck/selfcheck.py <project root> --task <key> --base <base> --files <your files> --format` (`{DF}/approaches/process/self-check.md`, "Running checks"); the full run before readiness is the orchestrator's; role run directly, without `/jdi` — `--full` at the end, when developers are not working; integration tests outside `verify.commands` — same script with `--integration` (`testing.md`, "Rules", `#integration-by-developer`); output — limited (`subagent.md`).

## Step 4 — Result

Could not write a test by the rules (no sample, a rule gets in the way, missing infrastructure) — a row for `{TASKS}/<key>/rules-log.md` in your result (row format — `{DF}/core/rules-evolution.md`, "Task deviation log"; the orchestrator writes it: a subagent does not edit the log, stop `subagent-rules-log`).

What is covered by autotests, what only by cases, the run result (or "not run"). Found bugs — a separate list with reproduction steps.
