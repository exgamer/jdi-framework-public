# JDI — how it works inside

A framework for AI agents that takes a task to a verified result — code, analysis, documents or text. One process for any task: study, ask all questions in one list, agree on what counts as done, work by plan, hand over for independent verification (by program where possible), fix, and turn lessons into rules verified "before/after".

Everything specific plugs in as modules (`modules/`); the core knows none of them:

| Kind | Modules |
|---|---|
| Direction — what the task is | Backend, Frontend, Mobile development (shared base `software`), DevOps (delivery and operation); Business analysis, Product (requirements), Documentation, Data analysis, Marketing (copy), Research, Legal documents, Books & courses |
| Stack — language and framework | Go, Go SDK (`gosdk-*`), PHP, Laravel, Python, FastAPI, Vue, Nuxt; SDK and organization modules of other sources plug into the same chains; mobile and other web frameworks — general rules of the direction until a stack module exists |
| Environment — where the agents run | Claude Code, opencode and [Codex](modules/codex/README.md) |
| Organization, hosting, IDE, tests | organization module (template `modules/_template/org/`), GitLab, IntelliJ IDEA (MCP), Playwright, visual check of screens (`ui-look`) |

A direction brings its chain of roles, checklist, result forms and its checks: code — analyzers, tests and review; analysis and texts — recount of numbers by script, sources and dates checked by a fact-checker, conclusions by a critic. Models are set per project: one model for everything, a model per role, or hybrid (chosen roles on a local model, the rest and the orchestrator in the cloud), with a card of each model's window and limits — so small local models get rule packs that fit.

A task goes as in a team: requirements → plan → work → independent check → fixes. The model does not decide disputable points itself: all questions — one list at the start, then work without stops. Every deviation from the rules is reviewed at the end of the task and may become a rule.

Setup — `./install.sh <project>`: a wizard asks the language, environment, directions, stack and models and copies only what the project needs into `<project>/.jdi/framework`. Then it checks the programs those modules need on the machine and offers to install the missing ones (`./install.sh --doctor <project>` — later or on a new machine). Rules are in English; you talk to the framework and get artifacts in your language.

*Terms:* **skill** — a command like `/jdi` that loads a role's instructions; **subagent** — a separate model instance with a clean context to which the orchestrator assigns one role.

## Problems it solves

| Problem | What the framework does |
|---|---|
| Code "average for the internet", not like the team's | reference modules (`modules/*/examples/`), author's style, stack checklist |
| Made-up library APIs | SDK/core references from sources: not in the reference — not in the SDK |
| Disputable decisions taken silently | a gap or dispute — a question to the user with options and a recommendation |
| Questions one at a time all day | one question list at the start |
| Breaking what the model did not see | impact map before code, review checks against it |
| The model checks itself | review — a separate agent without the development context |
| Rules get lost in a long session or the context overflows | each role — a fresh subagent; plan tasks are small, each with a list of what to read; on context compaction `/jdi` asks to restart the session and resumes from the recorded step |
| Whole files read for one signature | IDE index via MCP, without IDE — grep (`approaches/process/code-navigation.md`) |
| Mechanical rules checked by eye | analyzers with the framework's config (`tools/lint/`) |
| Dangerous actions | migrations, DB edits and cleanup, commit, push — only on an explicit "yes" for each |
| Rules go stale | task deviation log → review → rule change |
| Made-up facts and numbers in analysis and texts | sources saved as snapshots, numbers and quotes checked against them by script, unconfirmed facts removed or marked; a model without web does not invent sources |
| Conclusions that do not follow from the data | an independent critic: assumptions named, alternatives considered |
| Large context for small local models | rules in concise English, rule packs cut to the model's window; a small window — compact mode (section «Models: cloud, local, hybrid»); the full request checked against the window; session restart by context size, role counter, a prompt cut by the server or an empty answer |
| Empty or cut-off model answer taken as a result | an empty answer is an error: `result.py` after each role, runtime hooks, the next step (retry, smaller piece, stronger model, the user) by `models.py next`; `models.py check --probe` |

## How work looks

```
/jdi <task or tracker number>
/jdi --step <task>      # the same, stopping after each role
/jdi --full <task>      # full path always
/jdi --short <task>     # short path even when a sign is broken, except hard stops (migration, sensitive area, approval before code)
```

`/jdi` picks the route itself: document opinion, short path (small task), full path, bug — `/jdi-fix`; flags and signs — `approaches/process/role-chain.md`, «Request route».

Every route starts with a `git fetch` and a check against `origin/<main branch>`. Behind or not checked — a stop until you choose: update, read origin or go on with local. The session start runs the same check within 3 s (`approaches/process/git.md#start-check`).

The steps below are the development chain (directions Backend, Frontend, Mobile). A direction without code has its own chain from its module, e.g. business analysis: analyst → researcher (data and sources, numbers recounted by script) → fact-checker → critic → review; the questions list, result and deviation log are the same.

1. **Discovery.** Subagents in turn: requirements (`requirements.md`) → design, impact map, plan in waves (`design.md`, `plan.md`) → threat model for sensitive areas (`threats.md`) → test cases before code (`qa.md`). What can be learned from code and rules is learned without questions.
2. **One question list** with options and a recommendation; permissions the plan needs (commit, DB, external systems) are items of the same list — the «yes» is asked again at the moment of the action. You may answer "1 — yes, 2 — B, the rest per recommendation".
3. **Development** in small tasks, up to 3 developers in parallel (refactoring and migration — up to 5), each writes code with unit tests and runs analyzers on their diff.
4. **QA:** integration and e2e tests per the cases, regression along the impact map.
5. **Independent review** → fixes → repeat review on the delta, no more than 3 rounds.
6. **Result:** what was done, how it was verified and what was not, rollout and rollback, commit messages. Commit — on "yes".
7. **Deviation log review:** everything disputable in the task — one table: to the framework / to project rules / leave.

Between tasks — the project backlog `docs/backlog.md` (any direction): a task starts with its rows on the topic, ends by adding what was deferred, found outside the change or accepted as a risk. `add` checks related rows first; a session signal proposes a regular `backlog.py refine`. `/jdi` without a task shows the project summary — backlog, recent results, tasks and where they stopped (`approaches/process/role-chain.md#backlog`). The systems map `docs/systems.md` — what the project calls, who calls it, events and shared data — and the company infrastructure summary: give `/jdi` a file, a folder or text, it proposes rows or a summary and writes on «yes»; the analyst and the architect start from them (`approaches/process/systems.md`). After a system audit (`/jdi-audit`) — `systems.py link-audit <project> <workspace>`: each task of the project also sees the system context — its links, invariants, open findings and how fresh it is; git hooks and the end of each task keep it current, branches in work and two branches changing one link are shown; `/jdi-audit --context` refreshes the links and invariants without a full audit (`approaches/process/systems.md#context`).

When the user is needed (questions, the log, the commit, a session restart, a DB action) — `approaches/process/role-chain.md`, "Auto mode". Role order and what each reads — `approaches/process/role-chain.md`.

The project doc for any AI — `AGENTS.md` (the agents.md standard; `approaches/process/project-doc.md`): drafted by `tools/project/doc.py` on the first task, holds the project rules too, each role reads its sections, checked before each result, committed with the code. Task artifacts live in the project, `.jdi/tasks/<key>/`; task statuses are in `plan.md`, so after a session restart or in a new window "continue" is enough — the hook installed by `install.sh` reminds the session of the unfinished command (`tools/resume/resume.py`). `usage.md` — agent and token usage (`tools/usage/session.py spend`: from the runtime's sessions, slot `runtime.usage`).

### Example

A task — move a legacy archiving engine (PHP) into a new subproject. After discovery `/jdi` sent one list (excerpt, from the task's `answers.md`):

```
My understanding: we move the archiving engine from app/ to {subproject}; legacy and its consumers stay untouched.

1. Legacy and its consumers — untouched, switching over as a separate task?
   Recommendation: yes.
2. Where to put the component? There is no rule for a technical library without business logic.
   (a) {subproject}/Core/Archive/  (b) Domains/…  (c) Infrastructure/…
   Recommendation: (a) — Core/ is only for shared technical code (P-11).
3. Code form: move 1:1 or rewrite per the rules (DI via definitions, no static factories)?
   Recommendation: 1:1 — the old code's contract is preserved.
…
```

The answer — one sentence: "1 yes, legacy untouched. For the rest — this is a full migration, you may rewrite it to be convenient, keeping the contract is not required". Then — design, threat model, code with tests and two review rounds without questions. Disputable points meanwhile went into `rules-log.md` — 26 rows, 14 became framework rules: the place of technical libraries in `Core/`, security checks for archives (zip-slip, zip bomb, symlinks).

## Roles

| Command | Role |
|---|---|
| `/jdi` | main entry point: picks the request route itself — document opinion, short (small task), the full chain from task to result, bug — to `/jdi-fix`; `--step` — step by step, `--full` / `--short` — route by hand; without a task — resume an unfinished one or pick from the task journal |
| `/jdi-fix` | bug fix: failing test → cause → fix → review; a migration or new contract — to `/jdi`; `--step` — stops after the cause and after the fix, `--hotfix` — hotfix branch per the organization's branch flow |
| `/jdi-analyst` | requirements from a task, incl. a business one |
| `/jdi-architect` | technical design and plan with waves; modes feature / refactor / migrate |
| `/jdi-code` | developer of the project's stack: Go + Go SDK, PHP + Laravel and SDK modules, Python + FastAPI, Vue + Nuxt (module `modules/`); a direct run — only a small change, otherwise it proposes `/jdi` |
| `/jdi-security` | threat model before code (`design [<key>]`) and deep service audit (`audit [path]`) |
| `/jdi-audit` | audit of a system of several repositories from a workspace: manifest of repositories (a wizard), pinned commits, scanners, system map and C4, each component's security and quality, checks between services, findings with a delta to the last run |
| `/jdi-review` | Go/PHP review by the same rules; `--mr <id>` — MR via the hosting module, findings into the MR on «yes» to the plan (`--no-post` — the report only) |
| `/jdi-qa` | `cases` — test cases before code, `tests` — stack tests and UI autotests (Playwright) after code; no mode — both |
| `/jdi-factcheck` | non-code result: every number and quote against its source snapshot and data date; edits nothing |
| `/jdi-critic` | non-code result: conclusions follow from data, assumptions named, alternatives, completeness; edits nothing; installed only with a direction whose chain has a critic |
| `/jdi-parallel` | several tasks at once: stage map with dependencies and numbered ranges → after «yes» a copy per stage (git worktree on branch `<stage>` or a new repository), JDI installed, a `/jdi` session started per ready stage; shared `decisions.md`, status, restart of a crashed session; merging — by the user — `approaches/process/parallel.md` |
| `/jdi-mr` | reviewer comments in our MR (installed with hosting that has MR threads): threads → document → discussion → fixes → thread replies; `--all` — resolved threads too, `--no-post` — replies are not posted |
| `/jdi-intro` | a tour of capabilities for a new user: commands, modes, workflow, a first task for their goal; changes nothing |
| `/jdi-config` | project setup: `rule "<text>"` — a project rule checked against the framework; `module new org\|stack\|direction <name>` — own module, connected; `override <rule>` — only a rule marked overridable; `show` — modules, project rules, overrides, models |

What each does — `skills/<command>/SKILL.md`. In the `/jdi` chain roles are run by `jdi-*` agents (`agents/`, shared rules — `approaches/process/subagent.md`): each has a fresh context and a limited tool set, the model of each role — per `approaches/process/models.md`; no need to call them directly.

Scenarios:
- **New feature:** `/jdi <task>`. A small one — short path: questions → developer → gates → review (signs — `approaches/process/role-chain.md`, «Short path»); you can also run `/jdi-code` directly on the same small change, without questions and review.
- **Non-code task** (analysis, requirements, docs, copy, research, legal review, a course): `/jdi <task>` — the installed direction's chain; a direction not installed — `./install.sh <project>`, step «Directions» (`--directions` lists all of them, it replaces the list).
- **Document opinion** (spec, design, plan, article): `/jdi look at <document> and give your opinion` — one role, edits nothing.
- **Stack without a module** (Node backend, Kotlin, Wails…): `/jdi` works at the "no stack module" level — core and direction checklists, gates — the project's commands, no reference example (`core/contract.md`, «No stack module»).
**Stack level** (`tools/modules/check.py` prints it per stack module with its chain; `core/modules.md`, «Stack module level»):

| Level | Needs in the chain | What roles get | Stacks |
|---|---|---|---|
| full | basic + `lint`, `module.selfcheck`, `ab.task`; a chain with layer rules — also `layers.check` (the layer check a system audit runs) | architecture analyzer, self-check of the module, A/B | Go, Go SDK (`gosdk-*`), Laravel, FastAPI |
| basic | `checklist`, `structure`, `review.tags`, `example` | layers, paths and a reference example to compare with | Nuxt (analyzer and stand already there; no `ab.task`) |
| incomplete | `checklist`, `structure` | the form is taken from neighbouring project code, «no reference example» in the result | PHP without a framework (`php`): backend architecture and PHP rules apply; no layer tree and paths, reference example or architecture analyzer; Vue without Nuxt (`vue`): rules and analyzer; no own reference example (the Nuxt one is for reading, not in the slot); Python without a framework (`python`): backend architecture, Python rules and analyzer (ruff, mypy strict); no layer tree, reference example or layer contracts |
| no stack module | — | core and direction checklists, gates — the project's commands | other languages |

- **Legacy refactor:** `/jdi refactor <module>` — `approaches/process/legacy-refactor.md` — one legacy defects policy per task; differences — `.jdi/tasks/<key>/legacy-diff.md`.
- **Migration to another stack:** `/jdi migrate <module> from php to go` — `approaches/process/stack-migration.md`.
- **Bug:** `/jdi-fix <bug or key>` — `approaches/process/bugfix.md`; `--hotfix` — a hotfix branch per the organization's branch flow (slot `org.git`).
- **MR review:** `/jdi-review --mr <id>`.
- **Several tasks at once:** `/jdi-parallel <name> <tasks or roadmap>` — `approaches/process/parallel.md`.
- **Reviewer comments in our MR:** `/jdi-mr <id or url>` — `approaches/process/mr-threads.md`.
- **Service security audit:** `/jdi-security audit`.
- **System audit** (several repositories): `/jdi-audit` in a workspace folder installed with the direction `audit` (`install.sh --directions audit <workspace>`) — `modules/audit/system-audit.md`.
- **Project setup:** `/jdi-config rule "<text>"` (a project rule), `/jdi-config module new org acme` (own organization, stack or direction module in `.jdi/modules/`), `/jdi-config override <rule>`, `/jdi-config show`.

## Models: cloud, local, hybrid

Models are set per project by the wizard (`.jdi/models.json`, cards with each model's window and limits; `approaches/process/models.md`):
- **cloud** — Claude Code: by plan row size — developers and autotests on sonnet, a larger row or a failed one on opus, test cases and the thinking roles on opus (the runtime default; a new project gets it written as `.jdi/models.json`, no config — the same); opencode without a config — every role on the session model;
- **local** — one server model (Ollama or another OpenAI-compatible server) for everything, best through opencode (Claude Code reaches a server model only via a gateway); a session model with a window under 64K tokens runs `/jdi` in compact mode: a short orchestrator pack, short-path tasks and document opinions only, a larger task or a non-code chain — an honest stop with options (split, a bigger-window or hybrid model, by hand);
- **hybrid** — chosen roles (e.g. developer, QA) on the local model, the orchestrator, review and the rest in the cloud; Claude Code needs a gateway for the local roles (not installed automatically), opencode gets two providers.

Spend is measured on your own tasks: half the developer rows get a ready context pack (`context_pack`), half the short and fix tasks are coded by the main session (`self_code`); `tools/context/ab.py report` compares them and recommends switching either on or off (`.jdi/settings.json`).

Honestly: a 14B model on one 12 GB card manages small fixes at best and often fails them; the checks catch a bad result (an empty answer, red gates), they do not make the model better. For real tasks — hybrid or a bigger, faster model. Before work — `python3 .jdi/framework/tools/models/models.py check --project <project> --probe`; opencode step by step — `modules/opencode/SETUP.md`.

## What is checked by program

What a script can check is not left to a model; what a tool cannot see is printed as a "check by eye" list.

| Check | What it catches |
|---|---|
| Check gates (`tools/selfcheck/selfcheck.py`) | build, affected tests, linter and framework analyzers in one command, against a red base; the developer cannot finish while red |
| Go analyzers (`tools/lint/lint.py go`: golangci-lint v2 + framework `gocheck`) | layer and domain boundaries, storage via repositories, `ctx`, debug output, dropped or unwrapped errors, enum switches missing a value, injections and path traversal, secrets, nesting depth, imports, mapper `nil`, goroutine lifecycle, Swagger codes; a project on an SDK — SDK rules (the profile — by the project's modules) |
| PHP analyzers (`tools/lint/lint.py php`: phpstan, phpat, disallowed-calls in the project's container) | layers and domains, service locator, status set bypassing a transition, Eloquent relations, `env()` outside config, raw SQL, input bounds, side effects in a transaction, `strict_types`, mass assignment, routes; three levels by the project's modules — `php` (any PHP), `laravel`, an organization package-set profile over it (e.g. route rules: response middleware, `403` in Swagger) |
| UI tests (`tools/lint/lint.py playwright`) | fixed pauses, `assert` instead of `expect()`, checks in page objects, catch-all `except`, `goto` without a wait, unstable selectors |
| Frontend, mobile and DevOps line rules (`tools/lint/greps.py`) | secrets in a bundle or public env, tokens in browser storage, unsafe HTML; app secrets, cleartext traffic, exported components, plain storage; `latest` images, unpinned CI actions, privileged containers, TLS checks off, committed infrastructure state |
| Silenced checks (`tools/lint/diff_silence.py`) | a suppression marker without a reason or a weakened analyzer config in added lines |
| Request route (`tools/route/route.py`) | short-path signs of a `/jdi` request: files, modules, migration, API/event, dependency, sensitive area, approval |
| Impact of the diff (`tools/impact/impact.py`) | uses of removed enum values and declarations, lists missing a new value, env variables missing from `.env.example` and docs |
| Plan (`tools/plan/plan.py`) | parallel tasks on the same files, dependency errors, threat measures without a task, a migration without "yes", a task too large for the model, a row like historically heavy ones — a note to split |
| Dependency freshness (`tools/deps/outdated.py`, at review) | direct dependencies behind the latest version, an SDK below the module reference (tag `dependency-outdated`); an update — a separate task |
| Dependency vulnerabilities (`tools/deps/audit.py`, at review and in an audit) | known vulnerabilities of dependencies (Go — only what the code reaches); a reached one or one in a changed dependency — tag `dependency-risk` |
| Secrets in the git history (`tools/guard/leaks.py scan <project> --history`, in an audit) | a secret ever committed on any branch (in an audit — the pinned commit's history) — one row per file and line, the value never printed; rotate it; in a test path — [INFO] |
| Role result (`tools/guard/result.py`) | an empty or cut-off answer, a missing artifact, a report whose verdict disagrees with its rows; a report or `result.md` without the section «Unverified and inexact» or with a mark outside it, a document for people not through `report.base` |
| Facts (`tools/facts/facts.py`, `modules/<direction>/verify.py`) | facts without a source, numbers and quotes not in the source snapshot, recount of totals and economics |
| Models (`tools/models/models.py check`) | the full request against each model's window, missing addresses, an empty or cut-off probe answer |
| Stops before action (`tools/guard/guard.py`) | commit, push, DB, MR writes, secrets, sending data out — a "yes" prompt or a denial |

Rule tables — RULES.md in modules' lint/ (e.g. `modules/go/lint/RULES.md`), columns «Catches exactly» and «Remainder — agent»; all scripts — [TOOLS.md](TOOLS.md).

## How the rules are organized

The main file — `core/principles.md`; a short list of key decisions and open disputes — `core/decisions.md`.

```
core/            principles, core checklist (checklist.md), author's style (style.md), deviation log and its review (rules-evolution.md), decisions.md,
                 contract for roles (contract.md) and for module authors (modules.md)
approaches/
  process/       role chain, what to learn before start, analysis, impact map, code navigation, planning, refactor, migration, tests, self-check, review, security, MR
modules/         modules (core/modules.md): each has a module.json manifest with slots and requires; an installed copy has
                 only the project's modules with their chains and the runtime module
  software/      shared base of code directions: modularity, dependencies, interfaces on boundaries, contracts
  backend/       server direction (on software): architecture/ (layers, domain links, integrations, entities, REST API),
                 patterns/ (transactions, outbox, cache, idempotency, async, migrations, performance, payments), security
  frontend/, mobile/  client directions (on software): general rules until a stack module exists
  devops/        delivery and operation (on software): CI/CD, containers, Kubernetes/Helm, releases, observability,
                 proxy, backups, IaC, supply chain; line rules lint/greps.json
  business/, product/, docs/, data/, marketing/, research/, legal/, book/
                 non-code directions: own role chain (slot chain), result forms results/, checklist, form check verify.py where present
  go/, gosdk-github/  Go and Go SDK stacks (backend → go → gosdk-github): checklist, conventions, style, tags,
                 review checks, security, SDK topics sdk/ and reference, reference example examples/tariff/
  php/, laravel/  PHP stacks (backend → php → laravel → an SDK module): the same, reference example in laravel/examples/tariff/
                 the chain's checklist, conventions, style, tags, review checks, security, structure — assembled from
                 direction to SDK (layers assembly)
  python/        Python language stack (backend → python): checklist, conventions, style, tags, review checks, security,
                 packaging and tests; analyzer lint.py python (ruff, mypy strict at pinned versions through uv)
  fastapi/       FastAPI framework (python → fastapi): layers in src/<package>/, Pydantic, SQLAlchemy, Alembic;
                 profile fastapi (FAST rules, layer contracts by import-linter), project map part map.py
  vue/, nuxt/    web client stacks (frontend → vue → nuxt): checklist, conventions, tags, security, structure;
                 nuxt — FSD layers in src/ with thin app/pages, server routes server/api/, deploy image
  claude-code/, opencode/, codex/  runtimes and environment operations
  idea/          code navigation via the IntelliJ IDEA index (MCP); playwright/ — UI autotests (code directions only);
                 ui-look/ — visual check of screens: screenshots at 3 widths and mechanical findings (look.py)
  design/        UI/UX design (kind design): roles jdi-ux, jdi-ui, practices, result forms, verify.py, tokens.py (tokens
                 from a design tool), assessment of a built product; design-web/, design-mobile/ — one surface's practices
                 on it (slot design.surface)
  jira/          task tracker (kind tracker, any direction): a task by key issue.py (slot tracker.issue), a result
                 file → issues publish.py create|update|link (slot tracker.publish), API and objects of Jira, read-only
                 board snapshot fetch.py (slot tracker.api); writes — only on the user's «yes»
  jira-reports/  team reports stack (data → jira-reports, with jira): report layout, checklist, tags, training example
  gitlab/        hosting (kind host): MR, threads and replies via glab (slots host.*)
  audit/         system audit direction (on software, with report and pdf): /jdi-audit, audit.py and its scripts, the
                 assessment report form, scores
  pdf/, report/  tools (kind tool, any task, installed always): pdf — a document for people from a JSON spec (HTML, PDF,
                 Markdown; pdf.py); report — the base of any report on top of pdf; report kinds — in their modules
  _template/     templates of a direction, stack, organization, hosting, runtime and tool module (a tracker — like jira/): `tools/modules/new.py` makes a
                 module from them, `tools/modules/ready.py` lists what is left to fill
skills/          roles — /jdi* commands
agents/          jdi-* agents for the /jdi chain
tools/           scripts: gates, analyzers, route, impact, plan, results, facts, map, models, context packs, modules, resume,
                 journal, usage (TOOLS.md)
install.sh       installation into a project (repository only; INSTALL.md)
```

- **Priority:** project rules («Project rules» of `AGENTS.md` in the project root) > organization module > stack module > direction (`backend`) > core.
- **Modules and slots** (`core/contract.md`): the core knows no module paths — a role takes a module file by slot name (`checklist`, `structure`, `nav.code`…) from the table `python3 tools/modules/slots.py --project <project>`; no slot — the core rule or the step is skipped.
- **Core and stack checklists** (`core/checklist.md` and slot `checklist` — checklists of the chain's modules: direction, language, framework, SDK) — hard rules, one line each with a link to details: the core says what to do, the stack — how it looks in stack code with a link to the core anchor; both the developer and the reviewer work by both.
- **Review finding level** ([SECURITY]/[ERROR]/[WARNING]/[INFO]) is set only in tag catalogs: `approaches/process/review-tags.md`, slot `review.tags` (catalogs of the stack chain modules), security tags — `approaches/process/security.md`.
- **One rule — one place**, other files — a link. Roles load rules by the affected layers, not all at once.
- **SDK/core references** (`capabilities.md` — what exists, `reference/` — full API, `official/` — package docs) — in `modules/gosdk-github/sdk/` and in the `sdk/` of an SDK module.

### Reference examples

A reference example is a model module inside the framework: `modules/go/examples/tariff/` (Go without SDK), `modules/gosdk-github/examples/tariff/`, `modules/laravel/examples/tariff/`; the reference example's README links each file to a rule. Roles, review and checks compare only against it; a rule change that touches the reference example also changes the reference example.

Real projects the rules came from are only their origin: roles and checks do not read them; a project diverging from a rule is neither an argument nor a framework finding.

## How the rules change

1. During a task everything disputable goes into `.jdi/tasks/<key>/rules-log.md`: dispute, gap, contradiction, decision along the way, style correction, new review comment. Until the review these decisions apply only in this task.
2. At the end of the task — log review: per row to the framework / to project rules / leave. "To the framework" rows go to the framework maintainers as a proposal (`core/rules-evolution.md`, «Review at the end of the task»).
3. Disagree with a rule — do not work around it: propose a change to the maintainers.

### Source of truth

The framework is edited only in its source repository. `<project>/.jdi/framework`, `<project>/.claude/skills/jdi*`, `<project>/.claude/agents/jdi-*` are copies of it: they change only by `install.sh --update`, an edit in place stops the update (`INSTALL.md`, «Update»).

## Installation, tools

- [INSTALL.md](INSTALL.md) — requirements, `./install.sh <project>` (wizard or flags, local and hybrid models), update, removal, project setup (`/jdi-config`, own modules), IDE.
- [TOOLS.md](TOOLS.md) — every framework script with its main commands (checks, route, impact, plan, context packs, models, usage, journals, module scripts) and SDK references.

## Getting started

1. `/jdi-intro` — a tour of commands and workflow for your goal.
2. Read `core/principles.md`, the core checklist `core/checklist.md` and your stack's checklists along the chain (slot `checklist`: Go — `modules/go/checklist.md`, `modules/gosdk-github/checklist.md`; PHP — `modules/php/`, `modules/laravel/`, an SDK module's).
3. Look at the stack's reference example (slot `example`: `modules/go/examples/tariff/`, `modules/gosdk-github/examples/tariff/`, `modules/laravel/examples/tariff/`).
4. Run a small task through `/jdi --step` to see each role.

Non-code direction: steps 2–3 — the direction's `checklist.md` and result forms `results/` in its module.
