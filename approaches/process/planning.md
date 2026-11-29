# Planning and parallel work

The architect lays out the task: independent parts — simultaneously by several developers (subagents), dependent ones — in order. Tasks are **small**: each developer is a fresh context, and the task must fit in it with the rules.

## How to cut

- A plan task = a complete piece, checkable separately. **Complete** = builds, its unit tests are green, closes the R*/AC*/`qa.md` cases named in the plan. A fully working feature — after registration and QA, not every task.
- A task text — one action and a link to its source, per `core/principles.md#brevity`.
- Paths in «files» — from the project root; a project of several repositories (the project folder is not a git repository, the task's code is in a service folder) — from the service root, with the line `Paths from: <service folder>/` in the plan header (task size, `models.py pick` and the context pack read the files there).
- A rename task (a cleanup applying a naming rule, a package or type rename) lists its pairs «old → new» in «what to do» and includes the «Layer contracts» edit of `design.md`: the task artifacts must not keep old names (`role-chain.md`, «Accepting a role result»).
- No bare `|` inside a cell of the plan table (a shell pipe, «a | b»): it splits the row into extra columns and the tools read files, dependencies and status from the wrong cells — `\|`, words or `/` instead (`plan.py check` — a finding).
- For each task in `plan.md`: id, what to do, **files/directories it touches** (exact paths, `{a,b}` allowed; no `*`, `?`, `**` — the list goes to `selfcheck.py --files` and the role-finish gate; with the stack's mandatory files for what the task declares — a type callers of other packages fill or read, such as a method input or filter, goes to the stack's DTO file (slot `structure`), not the service file; a package constant or error — the package's file for it (slot `plan.shared-files`), also in an existing package; a file with logic — its unit test file; a task that runs a code generator (Swagger, mocks, SQL, protobuf) — the generator's output files or directory, and the command in the task text), **context** (which `design.md` sections and which rule files beyond the stack base it needs (a topic of a map-type slot — by key: `patterns: transactions`, `sdk.topics: domain`); the task's security measures — `threats: Th…`, added by the security engineer, `skills/jdi-security/SKILL.md`, Step 2a; the task repeats the form of an existing file or folder — `like: <path>`, `models.md#like`), the AC of `requirements.md` it closes — mark `AC: AC1, AC3–AC5` (with `requirements.md` and marks, `plan.py check`: every AC closed by a task, no unknown AC; no marks at all while AC are defined — a finding; the brief's "Done when"), which tasks it depends on, **status** (`pending` / `in progress` / `done` / `deferred` / `blocked` — waits for an external prerequisite: not started, its migration needs no «DB schema: yes» yet) — updated along the way, for continuing in a new session. The architect writes `pending`; statuses after it and the head line "Now: …" (`role-chain.md`, "Session restart", item 3) — only the orchestrator, the line — before `plan.py check` (it requires the line).
- <a id="shared-technique"></a>Shared technique two or more tasks need (rune truncation, money and phone formatting, masking, parsing DB constraint errors, cleaning a transport error of the address, reading JSON fields, tolerant JSON types of an external system — a number or a string, NULL values, a provider's test HTTP harness) — one wave 0 task puts it into the project's shared package (slot `sdk.helpers`), the other tasks use it — also a mechanic the plan will need in two or more tasks but the code does not have yet, and a cross-cutting requirement (localization, idempotency headers, pagination, error format) with its «where it lives» in «Layer contracts»; a developer who needs such a helper outside its files — a question to the orchestrator, not a copy (tag `duplicated-format-logic`); a small helper without state — a copy and a `sync:` line (`subagent.md`).
- A task that adds a dependency — the manifest and lock file of the stack (`go.mod` and `go.sum`, `composer.json` and `composer.lock`) in its files; two such tasks share a file — not parallel.
- A new migration whose file name carries a timestamp unknown before code — the migrations directory in «files» (`selfcheck.py --files` takes a directory as its files) and the migration's name part in «what to do».
- An acceptance criterion closed outside this task (frontend, an external system, another repository) — not a stub row: a line `AC outside the task: AC7, AC9 — <where it is closed>` under the plan table; `plan.py check` does not require a row for them.
- <a id="test-owner"></a>Tests in a task — the developer's level only (`testing.md`, table, column "who"): unit and integration of its module; e2e/feature (HTTP scenario from request to DB) — QA's, not a developer task.
- First — a minimal working slice with extension points; the rest — explicitly into the "Deferred" section (at the end it goes to the project backlog, `role-chain.md#backlog`).

## Parts
<a id="parts"></a>

A task whose `requirements.md` lists **Parts**, or whose design falls into pieces each a task by itself (own AC, own domain, service or repository, size M or more by «Task size» each), gets a `design.md` section **«Parts»**: a table `| Part | AC | Where (domain, service, repository) | Needs (part:result / part:contract / —) | Parallel with |`, the order — what runs one after another and why (a part uses another's code or data), what runs at the same time (no shared files, tables, contracts, or only a contract fixed first), the shared foundation (a contract, a shared model) — a part of its own, first. Not cut finer than a part a separate review makes sense for: a 2–3 file piece is a plan task, not a part.

**How to run them** — one more open question with a recommendation:
- **(a) one task, agents** — the default: parts share files, tables or a review; one repository; total up to L («Team»: waves and up to 3–5 developers in one working tree);
- **(b) separate sessions** (`parallel.md`) — two or more parts of size M or more that can move independently for hours, or parts in different repositories or services, or a total beyond one orchestrator's session; every part — its own `/jdi` task with its own requirements, design, review and spend.
Recommending (b), the orchestrator asks this before the threat model and the test cases (each part runs its own). (a) — `plan.md` as usual, parts as waves; (b) — `plan.md` only of the first part or none (the orchestrator stops after recording the answers and hands the parts to `/jdi-parallel`: one stage per part, the task text names the part and this task's `requirements.md` and `design.md` as its input).

## Task size

Limit per plan task:
- one module of one domain;
- no more than two adjacent layers (service + validator; controller + requests/responses);
- guideline — up to 8–10 created/changed files excluding tests;
- a UI component task includes its co-located files (style module, test, story) — not split off;
- a separate complexity (transactions with locking, concurrency, an external integration, legacy migration) — a separate task; an integration with several ports (backend direction, integrations rules, «One adapter package — one port») — one task per port, plus the provider client in wave 0 when ports share it.

Within the limit — one task: a small feature is not cut. Over the limit — cut **by layers** (scheme below). The limit is a guideline: a task of 12 same-kind files of one layer (DTO, enum) may stay uncut, reason — one line in `plan.md`. A new service skeleton (bootstrap, config, build, deploy files) — one or several wave 0 tasks, not bound by the files limit.

In practice: a developer who needed more than ~120 steps (tool calls) does not stretch the task — finishes a complete part (builds, own tests green) and returns a proposed split of the rest (`subagent.md`).

History: `plan.py check` notes a row like a past row of the project that was heavy (tokens above Q3 + 1.5 × IQR of past rows, the metrics journal) — cut it finer, or give the reason in one line.

Do not cut finer than "module × layer".

## Waves

```
Wave 0  (one executor): contracts — migrations, entities, DTOs, enums, repository interfaces
        (+ stubs for unit tests), in PHP — service interfaces; shared helpers; new service skeleton
Wave 1  (parallel): implementations relying only on wave 0 contracts —
        repositories (Infrastructure) ∥ domain services and Commands (on repository stubs);
        in PHP — also workflows/entry points that call only services via ServiceInterface
Wave 2  (parallel): what calls wave 1 concrete types — workflows and entry points in Go;
        in PHP — entry points that call Workflow/Command (they have no interface)
Wave 3  (one executor; over the size limit — by domain, below): registration — bootstrap/factories/providers/definitions, routes;
        with a test of the assembled app: each documented route answers neither 404 nor 405
Wave 4  (sequential): QA — integration/e2e tests per qa.md and regression over impact links
Wave 5  (sequential): independent review of code and tests ⇄ fixes (up to 3 rounds)
```

<a id="package-contract"></a>**Package contract.** Tasks of one wave that add code to one package (a workflow and a handler, two Commands of a module) need its shared files — errors, constants and enums, DTO fields, methods of its domain types (slot `plan.shared-files` of the stack module: Go — `errors.go`, `enum.go`, `dto.go`): those go to one task of an earlier wave — the package contract — that writes everything the wave uses, listed in «Layer contracts»; the wave's tasks depend on it and do not touch the shared files. Types the contract's port or DTO references (entities a port returns; slot `plan.contract-types`, Go — `entity.go`) — in the contract task too, or the package does not build. Not only wave 0: every wave that brings new errors, constants or fields to a package. A parallel task cannot own a shared file, and without an owner the developer puts the errors and constants into its own file or a literal — a cleanup round after the wave. A later task that brings its own constants (thresholds, 422 field names, SQL — Go: `enum.go`) or errors to a package whose shared file an earlier task owns, with no owner in its wave, — the file goes to its files, the task depending on the previous owner; ownership passes along such a chain. `plan.py check` notes a task creating a file in a package whose shared files no task of the plan owns, a task naming constants, errors or SQL for a package whose shared file only earlier tasks own, and a contract-types file created after the package's contract — hints, not findings: a package that gets no new errors, constants or fields (fakes, repository, transport, bootstrap, migrations) needs no owner and no reason.

Waves 4–5 are chain phases (`role-chain.md`, Phases 5–6), not `plan.md` rows: a plan row is a development task with files (`plan.py check` — a row without files or a QA/review row is a finding).

<a id="skeleton"></a>**New module skeleton.** A stack with a skeleton generator (slot `structure.sample`, `tools/gen/gen.py`) — a new module's skeleton is one wave 0 row (its task text names `gen.py module …`; over every layer, the task size limit does not apply — generated, not written; `plan.py check` skips it): `gen.py module … --dry` lists its files (the row's «files»), the developer runs it and fixes what it reports (`NOT REGISTERED`, `MISSING`, a generated file to rebuild); the layers' meaning — the rows of waves 1–3 over the skeleton's files (they exist: their tasks edit, not create); the registration (wave 3) — the skeleton already did it: wave 3 adds only what the skeleton did not (routes of new handlers, factories of new services).

A small feature — the same waves; its within-limit task may cover several layers; empty waves are skipped. Layers with little code (a workflow as a thin wrapper over one Command) are merged into one task.

A "module × layer" task loads rules only for its layer (`sdk.topics` slot topics: `infrastructure/*`, `domain`, `workflow`, `entrypoint/*` / their PHP equivalents), its files — a separate directory. Tests — per slot `architecture` (`contracts`), "Mocks in tests"; an entry point usually has no unit tests — "complete" = build/static analysis, QA checks the scenario via HTTP.

A shared component or helper found during planning (needed by two or more tasks) — its own wave 0 task, not part of the first task using it; tasks relying on it depend on it (`core/principles.md`, "Shared before specific"). Wave 0 may split by module (0a, 0b…) with many contracts and no file overlap. `refactor`/`migrate` modes — always by layers; the first wave 0 task — characterization tests (`legacy-refactor.md`, "Order", item 2), except a technical component without an external contract rewritten per the user's answer (same place, paragraph after the list). The task in which `Common` first appears in the project — in wave 0 also the test of its boundaries (`testing.md`, "Architecture test of the `Common` boundaries").

Test cases (`qa.md`) — before wave 0, in discovery (`role-chain.md`, Phase 1), not a plan task. Review — after QA (checks tests too), not in parallel.

Two tasks may run simultaneously only if:
- their **file sets do not overlap** (including shared ones: `app.go`, `definitions.php`, `routes.php`, `composer.json`, `go.mod`, migration files with the same date, a shared test base);
- neither reads the other's result;
- the contracts they rely on are ready (wave 0).

**"Depends on"** in `plan.md` — overlap of the tasks' files ∪ an explicit code dependency (the task calls a type or signature another one writes). Neither — no dependency (start — "Team", "Start when ready"). File overlaps without a dependency — script: `python3 {DF}/tools/plan/plan.py check docs/tasks/<key>/plan.md` (exit 1 — two tasks with shared files would run simultaneously; separate the files or add a dependency); code dependencies it does not see — the architect writes them.

**Changing an existing signature** (an interface method with implementations, a constructor or function argument with callers; a mechanical package rename or move — every importer) whose implementations or callers are other tasks' files: those files — in the same task, if within the limit; otherwise "context" of the changing task — `builds after: T…` (the tasks that update them; each depends on it): between them the build is red by plan, `selfcheck.py` reports such failures outside the task's files as "expected" while those tasks are not done (a build error anywhere outside the run's files too — the stack's slot `verify.build-errors`), and the gates of the listed tasks own them. Tests the change breaks by plan and QA rewrites in Phase 5 (an old expectation) — mark `fixed by QA: <test folders, test names>` in «context»: their failures in the developers' runs are "expected". A new interface or a new method without implementations breaks nothing — no mark. In the changing task's files (or its `builds after` tasks) — also existing tests of other components that use the changed signature or the replaced component, and the module's public entry (`index.ts`) when the task adds exports to it.

Edits to shared registration files (`app.go`, `*_factory.go`, `ServiceProvider.php`, `definitions.php`, `routes.php`) are collected into one wave 3 task, not spread over parallel ones. Registration of several domains over the task size limit — wave 3 splits by domain (3a, 3b…): a task per domain over its own registration files, depending on that domain's tasks; the shared files — one last task depending on them.

## Layer contracts

Plan cut by layers — `design.md` must contain the section **"Layer contracts"**: per module — repository interface methods (name, parameters, filters, sorting, what it returns), service/Command methods (input/output DTO, errors), DTOs between layers. Wave 0 codes it as is; the lower layer adds no methods "just in case", the upper one invents none. A method missing from the contract — a question to the orchestrator (`subagent.md`), not an edit of another's layer.

## Team

Several separate tasks at once (each its own copy and session) — not a team of one task: `parallel.md`.

- **No more than 3 developers at a time** (+ 1 QA in wave 4 and 1 reviewer in wave 5); **in `refactor`/`migrate` modes — up to 5**, if the "module × layer" split has no file overlaps. More tasks — they wait for a free slot or the next wave; **not merged to fit the limit** (only a couple of lines' edits in one layer may be merged; a group of `plan.py groups` — not a merge: its rows stay, one agent goes through them, see «Each task» below). Raise the limit — by measured waiting time on real features. A model config caps it by the card `parallel` of the code role's model: the number — the `parallel developers:` line of `models.py show`.
- **Start when ready, not by wave.** A task starts once all its `plan.md` dependencies are ready, not at wave end (the concurrent executor limit holds). The wave number is reading order, not a barrier; barriers — only wave 3 (registration: waits for all implementation tasks; split by domain — a domain's task waits for that domain's tasks, the shared-files task — for all) and waves 4–5.
- **One surface — one row.** A surface: code of one tools folder, one same-kind mechanical edit, or rule text. Rows of one surface — one plan row within «Task size», one check over its files. `plan.py check` notes small rows of one surface left apart.
- **Each task — a fresh agent; small rows of one surface — one.** A group of `python3 {DF}/tools/plan/plan.py groups docs/tasks/<key>/plan.md` (rows of up to 4 non-test files of one wave and one surface — `plan.py` `surface`: rules text, one same-kind mechanical edit, one tools folder; together up to 10, `GROUP_FILES`) is one agent: it starts when the dependencies of all its rows are ready, goes through the rows in the dependency order, one gate over their files; its id everywhere — the launch label, `selfcheck.py gate --id`, `models.py pick/next --id` — `T3+T4` (the gate finds it by itself; `plan_row` merges the rows), the rows' statuses in `plan.md` — `in progress` all at the start, `done` all together after the group's `gate --accept` (a row marked done earlier leaves the group: the gate would read the rest as edits outside the row) — a fresh agent per small row pays its start again, about half of an editing agent's spend goes before its first edit. Not across layers or packages (the task size holds). Continuing a finished agent (`SendMessage`) with a new task or review fixes is not allowed; a fresh agent has everything in the artifacts. Exception — a 1–3 step touch-up by the same agent (a comment, a doc line, a clarification) — no later than 5 minutes after the result and with the agent context under ~300K tokens (size — `runtime.ops`, "continue an agent"; larger — a fresh one, even for one line); later — a fresh agent with a precise brief (file, line, what to do); in `/jdi-fix` — also continuing the developer after "ok" on the cause and on one return to the test (`bugfix.md`, "Same developer").
- **Integration runs on a shared test DB — one at a time** (parallel ones — locking and timeouts): runs via `selfcheck.py` wait for each other themselves (`testing.md`, `#integration-by-developer`); an agent running them bypassing it (QA `tests`, e2e) — the orchestrator launches only when no other run on that DB is going. An agent's own throwaway container is not a shared DB.
- **Shared for all tasks of a wave** (lessons of past tasks, agreements, findings along the way) — one file `docs/tasks/<key>/brief.md`: the brief references it, does not copy; anything new and shared — a line there, not in each brief.
- <a id="handoff"></a>**Handoff** — a section of `brief.md`: from a finished task's report the orchestrator copies what dependent rows need (signatures, constructors, call order, «for T…» notes) as `- for T5, T7: <fact> (from T3)`; the dependent brief names the lines. No architect run for it: the next `sync:` delta checks them against `design.md`.
- Each parallel developer is a subagent and gets: a task from `plan.md`, `design.md` (reads the sections from the "context" column and "Layer contracts"), the list of stack rules and **the list of files it is responsible for** (does not go beyond): the boundary is the "files" column of its `plan.md` row; the brief and the column diverge — the orchestrator reconciles them before launch, the developer — a question to the orchestrator, not "the whole row".
- Parallel developers work **in one working tree**, not in `git worktree`: no commits during the task (`core/principles.md`, "Git"; characterization tests — `legacy-refactor.md`, "Order", item 2). Hence: task files do not overlap, parallel tasks do not touch shared files (test base, registration), each runs only its own test.
- **Check after each task** (orchestrator, no commits): the task's files — only from its list (the role-finish gate holds a developer that edited outside its row, `selfcheck.py gate`); gates over its files — `selfcheck.py … --files <task files>` (`self-check.md`, "Running checks"): the developer's last green run on the same content — from the journal, not repeated (a full build may fail on other agents' unfinished files). Registration (wave 3) — the same, over its files with affected selection. **Integration after a wave** — once, when its tasks are done: `selfcheck.py … --files <the wave's files> --integration` (a task with its own integration tests ran them itself — `testing.md`, `#integration-by-developer`); red — the task whose files fail fixes it before the next wave. **Red base** — lazy (`self-check.md`, "Running checks"). **Full run** — once, after the last edit, when nobody is working — without `--files`, with `--full` (`role-chain.md`, DoD). Red — fix before the tasks that depend on it.
- **Fixes after QA** (Phase 5) — their own `plan.md` row (`F1`, files, `AC:`) before the fixing agent starts: the gate attributes edits by rows.
- <a id="small-edit-row"></a>**A small edit along the way** (a found defect, a `delta.md` line's code side; one module, a few files, no new contract) — the orchestrator adds its row itself, no architect run. Condition — `plan.py check` passes on it; the edit itself has a mechanical check (gate, grep).
- A gap or dispute found by a subagent — per the new-questions policy from the brief (`subagent.md`; for the orchestrator — `role-chain.md`, "New questions along the way"). A task larger than the limit — the developer returns a proposed split (`subagent.md`).

<a id="delta"></a>**Design changes along the way** (an answer that changes the design, developers' findings, a cleanup after a wave, a framework or SDK update) — not an architect run each: the orchestrator writes a line each into `docs/tasks/<key>/delta.md` (what, why, the `design.md` sections and `plan.md` rows it touches), typed by its first word:
- `contract:` — a signature or contract a not-started row depends on (names that row): one `jdi-architect` in mode `delta` before that row starts, with every open line;
- `sync:` — the design catches up with code already written (fields, comments, signatures of done rows): batched, one delta run at the stage end (all rows of the stage started — a plan of several stages marks each row's task `stage <X>.`; without marks the plan is one stage) or before Phase 5 / Phase 6.

The brief — `delta.md` and the sections and rows, not «re-read the design». Test cases for changed criteria — one `jdi-qa` in mode `cases` with the changed AC only (the rest of `qa.md` untouched). The architect marks each applied line `— done (<sections, rows>)`; an open line after its run — the orchestrator asks why (a question, not a silent drop); open lines and section names missing from `design.md` — `result.py` findings at the architect's acceptance; a run while the current stage has rows not started and no `contract:` line names one of them — a `result.py` note to the orchestrator (not the role's fail).

<a id="stage-follow-ups"></a>**Stage follow-ups.** Small edits of files of done rows of a stage (a comment, a rename, a copy moved to a shared helper, a `sync:` line's code side) — one row «stage <X> follow-ups» (its files — the edited ones, within «Task size»; over it — one such row per module), launched once at the stage end or before a row that needs it — not a row and an agent per remark. `plan.py check` notes two or more pending rows of a stage touching only files of its done rows.

## Approval before code

<a id="approval"></a>Before code — a question to the user in the design (an item in `design.md` "Needs approval" and "Open questions"); the developer does not start such an item without an explicit "yes". Who approves and the organization's additions — slot `org.approval`; without it the user approves. Needs approval:

- **DB:** any schema change, including a new table in the own service — a separate item in the format of slot `patterns` (`migrations`), "DB schema"; the migration follows the approved schema, a deviation — approval again;
- **Architecture:** a new service; merging or splitting services; a change of how services interact; a new architectural pattern;
- **Structure:** a new domain; moving logic between domains; a change of shared libraries, an internal SDK or base components;
- **Contracts and integrations:** a public contract change (`impact-analysis.md`, "Backward compatibility"); a new external system, protocol or message queue;
- **Security:** an authentication or authorization scheme, the access permission model, secret storage, encryption, a new kind of personal data stored or a new place it is sent;
- **Infrastructure:** containers, CI/CD, environments, a new storage, broker or search engine;
- **Performance:** caching, background processes, queues, bulk data processing (`core/principles.md`, "Database actions");
- **New technology:** a library, framework, SDK, ORM, external service or development tool;
- **Interface:** when the UI design step ran (slot `design.roles` filled, a `new` screen or a changed flow) — its mockups (`skills/jdi/SKILL.md`, Phase 1, «UI design»); copy and style tweaks of an existing screen need no approval.

Not needed: implementation within the existing architecture without changes to structure, DB, infrastructure and public contracts; bug fixes; business logic per existing decisions. In doubt whether a change falls under the list — assume it does and ask. A change from the list found needed mid-task — that part stops until the answer.

What to show: the problem, the proposed solution, alternatives, risks, expected changes.

<a id="adr"></a>**ADR.** The architect proposes an architecture decision record in «Needs approval» when the item is: a new dependency or framework, a contract between modules or services, a data model or migration strategy, a security mechanism, a reversal of an earlier project decision. Not for a choice inside one task that the code shows. On «yes» — a plan task writes it with the code: the project's ADR folder and form; none — `docs/adr/NNNN-<short-title>.md` with status and date, context, two or more options, decision, consequences (the `doc-adr` topic of slot `docs.guides`, when filled). A reversal — a new ADR; the old one gets «superseded by ADR-NNNN». Why: the next developer sees why it is so, not only what.

## `design.md` format

Section content — `skills/jdi-architect/SKILL.md`, Step 3. Headings — **verbatim** as below, also in `plan.md` "context" (`design: Transaction boundaries`); a section added after the template (a cleanup, a delta of a later wave) — a `### ` subsection under the fitting template section, «context» may name it (`design: Cleanup of technical mechanics`); unneeded — omitted; "Concurrency" — always (at least "no concurrent spots"; except [`#concept`](#concept)). Checked by `result.py` and `plan.py check`.

```markdown
# Design — <key>

## What and why            — goal and acceptance criteria (links to AC*)
## Impact                  — impact map (`impact-analysis.md`)
## Domains and layers      — modules, the layer of each part, whether a workflow is needed
## API                     — method, URL, request, response, error codes
## Data                    — entities, migrations, indexes, cache, queues/outbox
## DB schema               — table per slot `patterns` (`migrations`), "DB schema"
## Transaction boundaries
## Concurrency
## Performance
## Needs approval          — "Approval before code" above
## Rollout and operations
## Sensitive areas
## SDK                     — Go
## List                    — PHP, a new paginated list
## New service
## Contracts               — changed contracts and the compatibility answer (O-29); `refactor` / `migrate` — inventory
## Stages                  — only a product of several stages: what each stage adds to domains and layers; detail — this task's stage only
## Parts                   — only a task of several parts: order, what runs at the same time, agents or sessions («Parts» above)
## Layer contracts         — the plan is cut by layers
## Open questions
```

<a id="concept"></a>Mode `concept` (a chain without `code`, `role-chain.md#system-step`): `design.md` only, no `plan.md`; the line `Mode: concept`, headings and content — slot `architecture` (topic `concept`); "Concurrency" is not required there.

## `plan.md` example

A feature within the limit (one module, thin layers):

```markdown
| id | task | files | context | depends on | wave | status |
|----|------|-------|---------|------------|------|--------|
| T1 | migration + model + RepositoryInterface + DTO + repository | database/migrations/2026_05_19_120000_create_tariffs.php, Infrastructure/Postgres/Billing/Tariffs/{TariffModel,TariffRepository}.php, Domains/Billing/Modules/Tariffs/{DTO,Repositories} | design: Data; sdk.topics: repository; patterns: migrations; AC: AC1 | — | 0 | pending |
| T2 | TariffCrudService + validator + Admin HTTP | Domains/Billing/Modules/Tariffs/{Services,Validators}, Entrypoints/Admin/Billing/Tariffs/{TariffController,TariffRequest,TariffResponse}.php | design: API, Layer contracts; sdk.topics: service, http; AC: AC2–AC4 | T1 | 1 | pending |
| T3 | definitions.php + routes.php | Domains/Billing/definitions.php, Infrastructure/Postgres/Billing/definitions.php, Entrypoints/Admin/Billing/routes.php | design: API | T2 | 3 | pending |
```

A large feature, split by layers (Go, modules tariff and discount):

```markdown
| id | task | files | context | depends on | wave | status |
|----|------|-------|---------|------------|------|--------|
| T1 | contracts: migrations, entities, DTOs, Repository interfaces + fakes of both modules | migrations/20260519120000_tariff_discount.sql, internal/domains/billing/{tariff,discount}/{entity,dto,repository}.go, internal/testsupport/billingfakes/{tariff,discount}.go | design: Data, Layer contracts; sdk.topics: domain; patterns: migrations | — | 0 | pending |
| T2 | tariff: Postgres repository | internal/infrastructure/postgres/billing/tariff/{repository,repository_test}.go | design: Layer contracts, Performance; sdk.topics: infrastructure/postgres | T1 | 1 | pending |
| T3 | tariff: service + domain Command | internal/domains/billing/tariff/{service,service_test,create_command,update_command}.go | design: Layer contracts, Transaction boundaries; sdk.topics: domain; patterns: transactions | T1 | 1 | pending |
| T4 | discount: repository | internal/infrastructure/postgres/billing/discount/{repository,repository_test}.go | design: Layer contracts; sdk.topics: infrastructure/postgres | T1 | 1 | pending |
| T5 | discount: service | internal/domains/billing/discount/service.go | design: Layer contracts; sdk.topics: domain | T1 | 1 | pending |
| T6 | create_tariff_workflow | internal/workflows/billing/tariff/{create_tariff_workflow,create_tariff_workflow_test}.go | design: Transaction boundaries; sdk.topics: workflow | T3, T5 | 2 | pending |
| T7 | Admin HTTP tariff | internal/entrypoints/admin/http/billing/tariff/{handler,handler_test,routes}.go | design: API; sdk.topics: entrypoint/http; architecture: rest-api | T3, T6 | 2 | pending |
| T8 | registration: bootstrap of both modules, app.go | internal/app/{app,billing}.go | sdk.topics: di | T2–T7 | 3 | pending |
```

T2–T4 start right after T1 (limit 3), T5 — when a slot frees up; T6 — as soon as T3 and T5 are ready, without waiting for T2/T4.

Deferred: scheduling a tariff by date (scheduled_at) — a separate task.
