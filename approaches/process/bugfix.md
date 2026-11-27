# Bug fix: order

Fixing a bug via `/jdi-fix`: reproduce with a failing test → find the place → narrow down to the cause → fix the cause → the test passes and stays. Code — by the stack rules (`skills/jdi-code`, stack module slots); the bug fix has no rules of its own.

## Boundaries — when it is not a bug fix

A bug fix changes behavior within the existing contract. Stop, propose `/jdi <key>` (`bug.md` goes to the analyst as input: `skills/jdi/SKILL.md`, Phase 1, item 1) if the fix needs:
- a migration or any DB schema change;
- a contract change: endpoint, request or response format, response code, event, public interface for other services, a cache format or table other services read, access model — new or different permissions, roles, middleware, a new visibility rule (restoring a check the contract already implies: record ownership, owner scope, an existing permission — `broken-access-control`, `tenant-scope-missing` — is a bug fix);
- an edit in more than one module or roughly more than 10 files excluding tests (`planning.md`, "Task size");
- a fix in another service or library (SDK, core) — here only the cause and a proposal to the user.

A sensitive area (`security.md`: authorization, payments, personal data…) is not a boundary: fix with a check of the stack's `security` slot over own code (developer self-check, `skills/jdi-code` Step 6), review always checks it; a threat model (`security.md`, `design` mode) is not needed — `security.md`, "Sensitive areas".

Fix beyond the boundaries — what was done (test, analysis) stays in `bug.md`, code is not edited. Bug test files (`bug.md`, "Test") stay in the working tree and enter the `/jdi` plan: the analyst sets the acceptance criterion "bug does not reproduce", the architect puts the test into the fix module's task (its files), the tree before the first wave is clean except for these files. `bug.md` sections not filled before the stop («Fix», «Corrupted data», «Out of scope») — the analyst fills them with links to the plan's tasks and requirements.

## Steps

1. **Analysis.** Expected, actual, reproduction steps, environment — from the request, ticket, logs, code. Expected behavior — from requirements, Swagger, tests and code; not from the buggy code. Unclear what is right, or no data to reproduce — a question to the user, not a guess.
2. **Reproduction — a failing test.** A test of observable behavior (response, record, event), in the layer where the bug shows with the cheapest test: unit if the cause reproduces without infrastructure, otherwise integration (`testing.md`, "Levels"). Test name — the rule that was broken (`TestSetDefault_ActiveTariffBecomesDefault`), not the bug number. Cause in a query condition, no DB in the test environment — a repository test with a mocked query builder checking the condition will do (as the stack's reference example does where it has such tests, slot `example`): the query condition is the observable behavior of that layer. Symptom masked at the entry point by another layer (binding, validation, a default) while a domain invariant is broken — a failing test at the domain level is the reproduction; the masking — in "Symptom". Run **before the code edit**: it fails with the bug's symptom (an assertion about behavior, not a compile error, a `nil` panic from the test or a missing fixture) — output in `bug.md`, "Test".
3. **Place.** From the symptom — back along the calls to where a value or decision first becomes wrong (`impact-analysis.md` — finding usages; navigation — `code-navigation.md`). Each hypothesis — checked by a run or by reading code, not by resemblance.
4. **Cause.** Narrow to one wrong place: condition, argument order, boundary, state, concurrency, data. Check: fixing only it makes the item 2 test pass. Several causes — a test each.
5. **Fix the cause** — per the core and stack checklists, at the cause, not where the symptom shows: a check or workaround in calling code with the cause unfixed — `bugfix-symptom-patched`. Same defect nearby (copied code, same pattern) — by search; fixed within the boundaries above, the rest — into the result. No incidental edits: refactoring, renames, style near the fix — a proposal in the result.
6. **Pinning.** The item 2 test passes and stays in the suite; the bug test and affected tests are run (developer — over own packages and paths, `subagent.md`); the full stack run — the orchestrator (`skills/jdi-fix/SKILL.md`, Phase 3; `self-check.md`). Other callers relying on the old behavior — by search, their tests run; behavior changed for them — a contract change (boundaries above).
7. **Corrupted data.** A code fix does not undo what the bug wrote while live: DB fields and rows, cache state, sent events and notifications, external system data. From the cause — what the bug could have written and where, how to find it (query, cache keys, event log) and how to restore it (an existing command or transition, key reset, resending, a one-off edit). A proposal to the user in `bug.md`, "Corrupted data", and in the result — not an action: a developer subagent never edits data; on stage/prod — only a ready command or SQL for a human (what will run, how many rows — `SELECT count(*)` on the same condition, how to roll back); a local DB, the shared development container — the orchestrator runs it on "yes" for each operation (`core/principles.md`, "Database actions"; cache reset and resending events — the same). The bug only read wrongly and wrote nothing — say so, with grounds.

**Does not reproduce with a test** (race, environment, prod data): stop — in `bug.md`, «Cause», hypotheses with what confirms or refutes them, and what reproduction needs; a question to the user. Code is not edited without the user's "yes"; a fix by hypothesis with a "yes" — the result says explicitly "not reproduced, fixed by hypothesis".

## Same developer

The same developer continues (`SendMessage`) in two cases — an exception to `planning.md`, "Team": after the user's "ok" on the cause in `--step`, and on one return to item 2 after the check before the fix; finding the cause and fixing it is one context. Fixes after review — a fresh agent.

## Check before the fix

By whoever runs commands (the `/jdi-fix` orchestrator), after the fix, regardless of the developer's output: `python3 {DF}/tools/selfcheck/selfcheck.py prefix <project root> --task <key> --test <bug test> [--symptom "<text>"] [--sub …] [--container …]` — the bug test on a copy of the pre-fix code with the test files of its own package (the module — by the test file: `web/` — the frontend's `verify.test`), then on the tree; an integration test — the environment as `--integration`; exit 0 — accepted; 1 — the fix is not accepted, the developer goes back to item 2 (the reason is in the output); 2 — did not run (the test not found, no slot, no test DB): say so in `bug.md` and the result, the reviewer then checks the item 2 output and the test itself.

## `bug.md`

`docs/tasks/<key>/bug.md` — the bug fix artifact instead of `requirements.md`/`design.md`/`plan.md`:

```markdown
# <key>: <symptom in one line>

Now: Phase N, next step — …   ← one line, written by the orchestrator before a session restart (`skills/jdi-fix/SKILL.md`, Phase 0)

## Symptom
Expected: … (source: requirement, Swagger, test). Actual: … Reproduction: steps, data, environment.

## Test
`<path>`: `<test name>` — level unit / integration. Before the fix: <output, failure with the symptom>. After: passes.
Check on the pre-fix copy: fails / passes / did not run (why).

## Cause
Place (`file:line`), what is wrong in it and why that produces the symptom. Rejected hypotheses — one line each, what refuted them.

## Fix
`Files: <path>, <path>` — first line, the files changed (the gate holds an edit outside them, `selfcheck.py gate`); the same defect in neighboring places — fixed / beyond the boundaries (where). Links — who else calls it, what was run.

## Corrupted data
What the bug could have written (DB, cache, events, external systems) — or "nothing" with grounds; how to find what is affected; how to restore — a proposal, executed on "yes".

## Out of scope
What is proposed separately (`/jdi`, SDK fix, nearby refactor) — or "none".
```

## Bug fix review

The reviewer (`skills/jdi-review`, `fix` mode) — the usual diff review plus:
- the bug test exists and checks the observable behavior from "Symptom", not the fix's implementation; the last `prefix` row of `checks.jsonl` — code 0; no test, or it did not fail before the fix — `bugfix-no-failing-test`;
- the fix is at the place from "Cause", and the cause explains the symptom; the symptom closed by a workaround with the cause alive — `bugfix-symptom-patched`;
- the diff has no incidental edits outside the cause and the same defect nearby — `scope-creep` (the project doc `AGENTS.md` or its bridge file updated or filled — not one, `project-doc.md`);
- "Corrupted data" covers everything the bug could have written given its cause (DB, cache, events, external systems), with how to find what is affected and how to restore it; no section, or a write location missed — `bugfix-damaged-data-unaddressed`;
- the fix did not go beyond the boundaries (contract, schema, modules) — otherwise a finding under the broken rule's tag and the conclusion "`/jdi` needed".
