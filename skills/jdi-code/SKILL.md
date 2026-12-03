---
name: jdi-code
description: "JDI developer: writes code with unit tests per the design, in the author's style, by the rules and SDK of the project stack"
trigger: /jdi-code
---

# /jdi-code

`{DF}` — `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

The stack is a project module. Stack-dependent things come via a **slot**: "slot `checklist`" — the files from row `checklist` of the slot table (`{DF}/core/contract.md`, "How a role takes a slot").

## Step 1 — Rules

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

The slot table comes in the `/jdi` brief; run directly — `python3 {DF}/tools/modules/slots.py --project <project root>`. No `stack` module — the "no stack module" level (`{DF}/core/contract.md`, "No stack module"): code form follows the project, "no reference example" goes into the result. Two stacks — the slot table of the stack of the task's files.

1. **Checklists** — the core one `{DF}/core/checklist.md` (what to do in any stack) and the stack one, slot `checklist` (form and stack rules; an item links to a core anchor): one-line hard rules, the basis of all work: core — in full, stack — the "always" sections and those of your layers (`{DF}/core/checklist.md#who-reads`).
2. `{DF}/core/principles.md` — always. Slot `structure` — always, **only the sections for your task's layers and files**: slots `structure.layers`, `structure.layer-contents` (needed layers), `structure.paths` (branches of your layers), `structure.new-module` (if the module is new) and `structure.tests`. Several layers — the needed sections for each; unsure — read it.
3. The rest — **by task**, via links from the touched checklist items:
   - slots `conventions` and `style` — the needed items;
   - slot `sdk.topics` — topics the task needs (key — a layer or topic; which when — slot `sdk.topics-guide`);
   - slot `patterns` — those referenced by `design.md` sections (transactions, concurrency, performance, cache, outbox…);
   - the task adds an error type, a translation at a boundary or a catch — `code-errors`; it sets up test structure, doubles or fixtures (not every test) — `code-testing`;
   - the task's code handles config, logs, an external call, a refactor, a new dependency or a cache — the common topics of slot `patterns` (`code-config`, `code-logging`, `code-external-calls`, `code-refactoring`, `code-dependencies`, `code-caching`) it touches; a hot path or shared state — `code-performance`, `code-concurrency`; a new class, interface or abstraction — `code-design-patterns`; a client app (screens, API client, session, offline, locales, accessibility) — `code-client`;
   - the task's project matches the marker of slot `sdk.self` (task in the SDK package itself) or the project is a shared library (a package other projects include) — `{DF}/approaches/process/git.md`, "Task in a library package", and slot `sdk.self-rules`;
   - a new/changed endpoint — slot `architecture` (`rest-api`) and slot `org.api`; an event (publishing or consuming), a new interface or port — slot `architecture` (`contracts`);
   - entry point, config, build, middleware, logging, metrics, healthcheck, Dockerfile — slot `architecture` (`service`) and slot `org.service`: the task does not lose what is mandatory in a service;
   - the task touches CI, images, manifests or deploy config — the `ops-*` topics it touches; mobile app code — the `mobile-*` topics it touches.

The project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»).

## Step 2 — Task

Mode `fix` (brief from `/jdi-fix`, `{TASKS}/<key>/bug.md` exists) — work order per `{DF}/approaches/process/bugfix.md`, "Steps", items 2–7: a failing test before the fix, the cause, fixing the cause, corrupted data (proposal only); bug fix boundaries — same file; Steps 1, 3–7 below — as usual, the task is `bug.md` instead of `design.md`/`plan.md`; the "small change" limit from the paragraph below does not apply in mode `fix` — instead the boundaries of `bugfix.md`, "Boundaries".

Brief "fix findings of `review.md` #…" — only the named findings, only in their files; a «not confirmed» [SECURITY] finding — the reproducing test first (`{DF}/approaches/process/security-audit.md#confirm-by-test`, «In a fix»); Steps 1, 3–7 — as usual, for these files. In mode `fix`, `bugfix.md`, "Steps", items 2–4 are not repeated (test and cause are already in `bug.md`); after the change — update "Fix" in `bug.md` (and "Corrupted data" if the finding is about it); the bug test changed — say so in the result.

`{TASKS}/<key>/design.md` and `plan.md` exist — only your plan task (a group `T3+T4` — each of its rows, one result), only in its files (what to read from `design.md` and the rules — the task's "context" column; "Layer contracts" exist — write strictly to them, code of other layers — only interfaces and DTOs, `{DF}/approaches/process/planning.md`); business rules and acceptance criteria — from `requirements.md` (R*, AC*). The `threats: Th…` measures of your task (`threats.md`) are mandatory, like readiness criteria. No `design.md` — only a **small change** is allowed: all signs of the short path (`{DF}/approaches/process/role-chain.md`, "Short path"). Otherwise — stop and propose `/jdi` (or `/jdi-architect`).

## Step 3 — What the SDK already has

A library call (SDK, framework, any dependency) — first `python3 {DF}/tools/sdk/sdk.py <project root> find <Name>` (`Type.Method`, `Class::method`) or `search "<words>"`: signature, doc line and `file:line` from the library of the project's version, a few lines instead of the reference; «not found» — the symbol does not exist. Per slot `sdk.lookup`: the project's SDK version, reference (the map of what exists), documentation. Own solution for what the SDK has is an error; what is not in the reference is not in the SDK. No slot — the dependency sources in the project (`vendor/`, module cache); a plain-language project without SDK — the step is skipped. A subagent does not edit `design.md`: findings and questions go into the result to the orchestrator.

Copying a mechanic from another package (its second use) — stop before the code with a «shared component?» question to the orchestrator (`{DF}/approaches/process/subagent.md`), no copy «for now». A mechanic the rest of the project will likely need and the shared package lacks (no second use yet) — a «shared component?» question to the orchestrator in the result (`{DF}/approaches/process/subagent.md`), kept private in your files meanwhile. Format conversion (phone, IIN, card, money, dates) — the order from `{DF}/core/style.md`, "Repeated handling — one helper", search places — slot `sdk.helpers`; an inline copy is an error.

## Step 4 — Sample

Declarations, signatures, samples — per `{DF}/approaches/process/code-navigation.md` (IDE via slot `nav.code` if available, else grep; your module's section in the map — same file, "Project map"; run directly — also the IDE check, same file).

- **Form** — per the reference example: layout, names, declaration order, error and comment style. The reference example — slot `example`: do not read its README in full, only the header and the "file → rule" map rows for **your task's layers and files** (`grep` by layer path or file type; several layers — rows for each); reference files — only those named in these rows. Organization agreements in it (URL scheme, response wrapper, text language) are a sample only with an organization module (`org.*`) in the slot table; otherwise — as in the project (slot `architecture` (`rest-api`), `{DF}/core/style.md`, "Language").
- **Details** (fields, business rules, neighboring dependencies) — from a neighboring module of the same type in the project.
- A neighboring module differs from the reference example (old naming, workflow in `services_factory`, `*Command` in `Workflows/` etc.) — form per the reference example, do not copy the difference.
- Legacy and neighbors are not samples where they conflict with rules: only contracts and business rules carry over from legacy, the implementation (check layer, type form, filters, validation) — per the checklist (`{DF}/approaches/process/legacy-refactor.md`, "What carries over from legacy"); name the difference in the result and in `rules-log.md`. A change of data or responses vs legacy — `legacy-refactor.md#legacy-defects` (the row — `tools/legacy/legacy_diff.py add`).

## Step 5 — Code

- Write per the checklists and slot `structure`; decisions from the `design.md` sections "Transaction boundaries", "Concurrency", "Performance" are mandatory.
- **Stack questions before code** — slot `design.questions`: the decision must be in its `design.md` section. No section and the slot's case requires a question — a question to the user (subagent — to the orchestrator, does not edit `design.md`), do not start code for that part.
- **DB** — you do not run migrations, seeds, bulk edits, cleanup without a "yes" (`{DF}/core/principles.md`, "Database actions"); a subagent returns a question to the orchestrator.
- **Migration** — strictly per "DB schema" of `design.md`; another field/table — a question, not a change (slot `patterns` (`migrations`), "DB schema").
- **Unit tests — together with code**: your task's R* rules, error branches, unit-level AC*; rules — `{DF}/approaches/process/testing.md` (`#unit-cases`), layout — slot `structure.tests`. New logic without tests — task not done.
- Ids of plan and design (R*, AC*, Th*, D*, OQ*, T*) never go into code, comments or test names — the meaning instead (`task-artifact-ref-in-code`).
- A gap, dispute, open item of `core/decisions.md`; "the project does it, the rules don't say" — do not decide silently (`{DF}/core/principles.md`, "Gaps and disputes"); in `/jdi` and as a subagent — per the orchestrator's new-questions policy (`{DF}/approaches/process/subagent.md`: approvals before code and breaking contract changes — always deferred).
- **Impact:** before changing an existing symbol, route, event, table, enum — usages per `{DF}/approaches/process/impact-analysis.md`, against "Impact" of `design.md`; missed — add to the map.

## Step 6 — Self-check

Go through the **checklists** (core `{DF}/core/checklist.md`, stack — slot `checklist`) for every item your code touches (marks **E**/**W**/**I** — levels of the tag catalog `{DF}/approaches/process/review-tags.md` and tags of slot `review.tags`, the review comes with the same), and `{DF}/approaches/process/self-check.md`. `threats.md` or sensitive areas exist — also `{DF}/approaches/process/security.md`, "Measures by topic", and slot `security` ("Signs in code") for your code. Build, tests, linter, analyzers — one `selfcheck.py` command (`self-check.md`, "Running checks"; no `{TASKS}/` task — key `--task` from the branch name, `/` → `-`; a `/jdi` subagent — with `--files <your files>`, `subagent.md`): new failures in your code are fixed before handing over; in IDE mode — also `lint_files` on your files. In the result — the command and its summary line; not run — say so.

A task that changes a screen and slot `ui.look` filled — after green gates, the visual check of the changed screens: open every screenshot, fix, run again (`ui.look`, «When»); its last line — in the result.

## Step 7 — Result

What was done (files), what is deferred, which rows were added to `{TASKS}/<key>/rules-log.md` (row format — `{DF}/core/rules-evolution.md`, "Task deviation log"; a subagent returns them to the orchestrator); you do not edit rules yourself. Extracted domain-neutral code needed in several places — what and where to propose to the user, slot `sdk.upstream`; you do not edit the SDK and dependencies yourself (`{DF}/core/style.md`, "Technical mechanics — as a component"). No commit or push until the user explicitly confirms.
