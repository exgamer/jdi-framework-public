# Core and module contract

The core is `core/`, `approaches/`, `regulations/`, roles `skills/` and `agents/`, tools `tools/` and `install.sh`. The core knows only this contract and no module paths — in text or scripts (maintenance separability check); core and each module can live in their own repository. Everything that depends on the direction, language, SDK, runtime, IDE, hosting or organization lives in a module `modules/<name>/` and reaches a role through a **slot**: a place in the module the role takes by name ("stack checklist", "structure", "reference example").

For module authors — manifest, module kinds, slot table, stops file, override declaration, contract version: `core/modules.md`.

## No stack module

<a id="no-stack"></a>No module for the project's language (Node backend, Kotlin, Wails…) — level "no stack module", not a refusal. The slot table is core and direction (`slots.py`, table "(no stack module)"); no direction in the project list — ask the user at the start of the task (`backend` or no direction), the answer goes as a line into `.jdi/modules.json`. Roles work by the core and direction checklists; code form, layout and style — by the project (its linter, README, neighbouring code); `selfcheck.py` gates — the project's commands (`verify.commands` of the project list, below); no framework analyzers — rules by eye; no reference example — "no reference example" in the result. The user is told this at the start of the task. Empty project (no code) — before code, offer a stack module from the template `modules/_template/stack/` (`modules/_template/stack/README.md`); the module goes into the framework when the stack repeats and a reference example appears.

## Project module list

The project's modules — `.jdi/modules.json`, committed (a team agreement).

```json
{"modules": [{"name": "<name>", "source": "{DF}/modules/<name>"}],
 "verify.commands": ["make test", "npm run lint"]}
```

`verify.commands` — for a project without a stack module (section «No stack module») or for the folder of a listed direction next to a stack (below): check commands from the project's `Makefile`, `package.json` or README, written on the user's "yes"; `selfcheck.py` takes them instead of the direction's commands. A mixed project (a stack module plus a listed direction outside its chain — a web client in `web/` next to a Go service): the project's `verify.commands` and that direction's `lint` slot run as side checks for the files under the folder holding the direction's `suggest` file (a test module named in the list — its analyzer, slot `lint.engine`, on each folder holding its own `suggest` file; each side check — only for changes under its folders) (`selfcheck.py`), the stack's checks — for the rest.

No list — modules are detected by `detect` of all manifests (and `default`); offer the user to write the list: `slots.py --project <root> --write`. `install.sh` offers the same on install.

An own project module (`tools/modules/new.py --path`, `/jdi-config module new`) — `source` with its folder from the project root (`.jdi/modules/<name>`) or absolute; it is not copied into `{DF}`, the slot table gives its files by that path.

<a id="language"></a>**Language.** Replies to the user and task artifacts — in `.jdi/settings.json` `language` (`{"language": "ru"}`, committed, set by the setup wizard); none — the language of the user's request. Section headings, table columns and marks of a framework artifact template (`design.md`, `plan.md`, `threats.md`…) — verbatim as in the template, not translated: roles and scripts find them by name (`tools/guard/result.py`, `tools/plan/plan.py` check them; older Russian forms are read too); script output pasted into an artifact or brief (slot table) — as printed. Framework maintenance journals — out of scope.

## How a role takes a slot

A role does not search module files itself; at the start it runs:

```
python3 {DF}/tools/modules/slots.py --project <project root>
```

It prints a "slot → file#anchor" table: the source module of each value, and for a missing slot — the action from the "missing" column. `/jdi` passes this table to agents in the brief. The table is built per **chain** — the most specific stack module and everything it stands on (an SDK module → `laravel` → `php`); a project on two stacks (Go and PHP) gets two tables. How a slot filled by several chain modules is assembled — the "assembly" column:

- **layers** — the role reads all chain modules' values from general to specific (language → framework → SDK); on conflict the more specific wins. Assembled this way: checklist, conventions, style, security, tags, review checks and structure (`structure` — the whole file): language rules are not lost under SDK rules; an item moved whole into a more general module stays as a pointer line with its old number — other files reference the numbers;
- **replace** — only the most specific module's value is read (reference example, layout — `structure.paths`, `structure.new-module`, `structure.tests` and the direction's layout slots, analyzers, check commands, SDK, A/B task). A `map` slot (`sdk.topics`, direction slots `architecture` and `patterns`) is replaced by key: topics of the general module (Laravel) stay, a topic with the same key in the specific one (an SDK module on top of it) wins. A "replace" slot filled by two modules of one table not linked via `requires` (e.g. two navigation modules) — an error: `slots.py` does not build the table until the user removes one from the project list.

The direction stands first in the chain (shared software direction → `backend` → `php` → `laravel` → an SDK module): its layers are read before the language's. A direction without a stack (a project with no stack module, or an area without code) — its own table: core → direction → environment and others → organization.

`selfcheck.py` and the slot table use the same chain owners. If several independent check chains apply, select the chain of the step with `--module <chain owner>`. Record and accept runs for that chain. A result from another chain cannot satisfy the gate.

The organization module goes last in every table — after the stack chain and the environment, navigation, test, hosting and tracker modules: order "core → direction → language → framework → SDK → organization → project".

Project rules («Project rules» of `AGENTS.md`, `/jdi-config rule`) override any module, except what is not overridable (section «Rule override»).

## Task chain

<a id="chain"></a>The `chain` slot of a direction module: steps in order, each `role` or `role:level`. Core roles: `analyst`, `architect`, `security`, `qa-cases`, `code`, `qa-tests`, `review`, `factcheck`, `critic` — `/jdi` steps (Phases 1, 4–6) and checking a result without code: checking facts against sources and critiquing conclusions (`approaches/process/sources.md`); a module's own role — from the `roles` slot. Levels of checking a step result: `program` — «verified by program» (`selfcheck.py` gates, `verify.commands`), `critic` — «verified by critic» (the step is an independent role: no context of previous steps, edits nothing, report only), `none` — «not verified»; the step's level goes into the task result. No slot — the whole `/jdi` chain (`approaches/process/role-chain.md`, «Direction chain»).

## Task folder

<a id="task-folder"></a>The artifacts of a task (`requirements.md`, `design.md`, `plan.md`, `qa.md`, `rules-log.md`…) live in one folder per task: `{TASKS}/<key>/`. `{TASKS}` is a notation for rule text — `.jdi/tasks` from the root of the repository the task runs in. It is defined here and in the role header line (`` `{TASKS}` — `.jdi/tasks` there, the task folders ``); rules, templates and slots name the folder only as `{TASKS}/<key>/`, they do not repeat the literal. A nested repository of a multi-repository project has its own `.jdi/tasks/<key>/`.

- **Code source** — `tools/modules/workdir.py` (`TASKS_REL`, `task_dir(root, key)`, `check_key`): a script never builds the path by hand. The workshop check `onesource.py` finds a literal.
- **Stops** are the exception: `core/guard.json` and a module's `guard.json` are static data and keep the literal path (`.jdi/tasks`, `.jdi/parallel`). The format and the contract version do not change; a module's own `guard.json` with the old path `docs/tasks` stops matching and must be moved to the new one.
- **Programs of `/jdi-parallel`** — `.jdi/parallel/<name>/` of the main copy, from the same source (`PARALLEL_REL`, `parallel_dir`); written out as a literal in rule text.
- **Old layout** — `docs/tasks/<key>/` and `docs/parallel/<name>/`. `install.sh` (install and `--update`) moves the folders that carry a JDI sign (`move_tasks.py`); a folder without one stays. After the move only the new place is read; a task or program left in the old place is named in the session hint and by `journal.py status`.
- **Not merged** — `.jdi/tmp/tasks/<key>/` (run logs) stays a separate folder.
- **`task_artifacts`** — `local` hides `{TASKS}` through the line `/tasks/` of `.jdi/.gitignore`; `committed` leaves it tracked. Program folders are not hidden by either mode.

## Stops before action

A "not without a yes" or "never" rule that is visible from the action itself (shell command, edited path) does not rest only on the role text: a **stop** catches it before execution — a runtime hook (`runtime.ops`, line "hook"). The rule text stays in the core or module; the stop backs it up, not replaces it; a rule not visible from the action relies on the role text and review.

Stops are data: core — `core/guard.json` (Git, «Database actions», personal data — `SELECT *` without `LIMIT`, «live-data», secrets in a commit — `core/principles.md`), module — the `guard` slot; file format and command parsing — `core/modules.md`, «Stops file». The role asks for "yes" per the rule text; the runtime's prompt is the second line.

## Rule override

<a id="not-overridable"></a>Not overridable — neither by a module nor by project rules: a rule with [SECURITY] and `core/principles.md`, «Gaps and disputes» (a project rule «decide gaps yourself» would let roles pick for the user silently). A module cancels or weakens only a rule with an anchor and the mark "overridable by a module" on the same line. `slots.py` prints the chain's overrides under the slot table: the role writes code per the override, the reviewer does not count it as a core rule violation. How a module declares an override — `core/modules.md`, «Rule override».
