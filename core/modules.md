# Modules: for module authors

Contract version: **0.28**. While 0.x it may break; all modules are fixed in the same commit. With the first third-party module it becomes 1.0 and follows semver: a slot is renamed via a synonym, the installer warns about the rename. **Compatibility** of a module of another source (an own module, a module pack with `pack.json`) — one rule (`tools/modules/manifest.py`, `compatible`): 0.x — only the same version; from 1.0 — the same major and the module's minor not above the core's. `install.sh` (install and `--update`) stops on an incompatible module or pack and changes nothing; `tools/modules/check.py` checks own modules by the same rule, framework modules — the exact version.

How a role takes a slot, a project without a stack module, the task chain, stops before action and overrides for the role — `core/contract.md`; here — manifest, module kinds, slot table, rules for module and core authors.

<a id="principles"></a>
## Principles

JDI does tasks of any area: the core drives a task through a chain of roles, areas plug in as modules. Development is one direction among many.

- **The core knows no area.** A module plugs in by its folder and slots; adding it edits no core file and no tool. A gap a new module hits — a new core slot, not a special case. Tools take module lists from the manifests (`tools/modules/manifest.py`).
- **Links — only by slots of the chain** (`requires`; section «Module»).
- **One capability — one source.** An analyzer, a layer check, a scanner, a map, a checklist is defined once. Every role and direction that needs it — writing, review, fix, audit, a non-code direction — calls that source, not a copy.
- **General to specific.** Chains go from general to specific: programming principles → a direction → a language → its framework → an organization's SDK on it. A rule lives in the most general module where it is true; a specific module keeps only its own part (its names — field `vocab`). Installed together, they add up: «layers» slots stack, «replace» slots take the most specific (section «Slots»); the general one works alone too.
- **Areas combine.** Any project connects a module of another area — a tracker, data reports, a document renderer — and its roles take the capability by slot (sections «Tracker module», «Tool module»).
- **Static first** — `principles.md#mechanics-first`.

## Module

A folder `modules/<name>/` with a manifest `module.json` and a `README.md` (what is in the module and for whom). A module references only its own files, the core and modules of its chain (from `requires`, transitively) — by relative path with an anchor (SDK → language: `../<language>/` + file + `#anchor`). A module outside the chain it never references: the project may not have it (`tools/modules/check.py` — finding).

Manifest:

```json
{
  "name": "gosdk-github",
  "version": "0.1.0",
  "contract": "0.7",
  "kind": "stack",
  "description": "Go SDK (gosdk-*, GitHub)",
  "requires": ["go"],
  "detect": [{"file": "go.mod", "contains": "github.com/exgamer/gosdk-"}],
  "tools": [{"name": "swag", "check": "swag --version", "required": false, "why": "Swagger regeneration",
             "install": {"macos": "go install github.com/swaggo/swag/cmd/swag@latest", "url": "https://github.com/swaggo/swag"}}],
  "slots": {
    "checklist": "checklist.md",
    "structure": "structure.md",
    "structure.layers": "structure.md#layers"
  },
  "overrides": {},
  "ab": {"code": ["checklist.md", "sdk/**"], "review": ["review-tags.md"]}
}
```

- `kind`: `direction` — work direction (`backend`; later client and non-dev areas), section «Direction module». `stack` — language, framework or SDK; a project has one or more. `runtime` — the roles' runtime, exactly one. `nav` — code navigation, optional. `test` — test kind, optional. `host` — repository hosting (MR, threads, replies), at most one per project (section «Hosting module»). `tracker` — task tracker (an issue by key, the tracker's API and objects), at most one per project, any direction (section «Tracker module»). `org` — organization agreements, at most one per project (section «Organization module»). `design` — UI/UX design roles for tasks with screens (slot `design.roles`), optional, any direction with a user interface; a design module of one surface stands on the shared one (`requires`) and fills its declared «layers» slots (`design-web`, `design-mobile` on `design` — slot `design.surface`). `tool` — a capability any module or task may use (a document renderer, the base of a report), belongs to no direction (section «Tool module»).
- `requires` — modules this one stands on: SDK — on a framework or language (an SDK module → `laravel` → `php`, `gosdk-github` → `go`), language — on a direction. Transitive; a cycle or a missing dependency — check error.
- `detect` — project signs: a file in the root, optionally with a substring; one matching sign is enough.
- `tools` — programs the module needs on the machine (`[]` — none); the chain's and the core's (`core/tools.json`) are added, a name in several — once, `required` if any says so, the highest `min`. Item: `name`, `why`, `required` (bool); `check` — shell command, exit 0 — present (none — checked by hand; `{DF}` — the framework root); `version` — regex with one group over its output, `min` — lowest version; `ready` — `{"check", "fix"}`: installed but not usable (not authorized, daemon stopped); `install` — `macos`, `linux` (command), `url`. `slots` — slots of the module whose commands run it (`["layers.check"]`): a system audit lists it with the scanners' programs before the run (phase 1a). Checked and offered for install by `tools/install/doctor.py` (wizard step «Requirements», `install.sh --doctor`); `--maintainer` — also the framework maintainer's (repository only).
- `default: true` — the module is connected when the project has no module list (runtime, common test kinds). A module without `detect` and `default` is connected only by the project list.
- `title` — short English label in the setup wizard (`tools/install/wizard.py`); required for a direction, optional for others (no title — the name).
- `suggest` — a direction, a design or a test module: file name globs (`[{"file": "package.json"}]`); a direction or a design module — the wizard preselects it when the file is in the project root, nothing connects by it (unlike `detect`); a direction next to a stack — its side checks run for the folder holding the file (`tools/selfcheck/selfcheck.py`); a test module (`pytest.ini`) named in the project list — its analyzer (slot `lint.engine`, `tools/lint/lint.py <name> <folder>`) runs as a side check on each folder holding the file, for changes there.
- `recommends` — a direction or a stack: extras modules (design, test, tool…) the wizard preselects on a first setup when the module is in the chain of a chosen direction or stack (`"recommends": ["design-web"]`); nothing connects by it.
- `slots` — slot → value per slot kind (table below). Paths are relative to the module folder; `#anchor` is `<a id="anchor"></a>` in the file — at the start of its item (after the number or bullet) or in a heading: the section is read from the anchor to the next anchor or heading.
- `overrides` — overrides of rules of the core or of a module of its chain, optional (section «Rule override»).
- `declares` — direction, design and tool modules only: slots it declares (section «Direction module»).
- `vocab` — a framework, SDK or organization module: names only it has (e.g. `["Eloquent", "DB::"]`); the framework's maintenance check finds them in general modules of its chain and the core — a specific rule in a general place.
- `ab` — module files that affect code writing (`code`) and review findings (`review`); by them `/jdi-rule`, Step 3a, decides whether A/B and a review on a real MR are needed.

**Stack module level** — `tools/modules/check.py` computes it from slots filled in the module's chain (itself and everything from `requires`). Mandatory: `checklist`, `structure`; a chain without them is rejected. Basic also needs `review.tags`, `example`; full — also `lint`, `module.selfcheck`, `ab.task`, and for a chain with layer rules (`structure.layers` or `structure.layer-contents`) — `layers.check`. Below basic — level "incomplete": the module is accepted, the role writes the needed form after a neighbouring project module, "no reference example" goes into the result (e.g. `php`).

**New module** — `python3 tools/modules/new.py <kind> <name>` from `modules/_template/<kind>/` (`direction`, `stack`, `org`, `host`, `runtime`, `tool` — `modules/_template/runtime/README.md`, `modules/_template/tool/README.md`), own roles — `new.py role <module> jdi-<role>`; what is left to fill — `tools/modules/ready.py <folder>`. An own project module outside the framework — `--path <folder> --project <root>` (`/jdi-config module new`), a line in `.jdi/modules.json` with its `source` (`core/contract.md`, «Project module list»).

## Core reference to a module

The core references a place in a module **by slot and anchor, not by item number**, not by path `modules/<name>/…`: `conventions#sdk-source`, not "`conventions.md` item 23" (renumbering would silently retarget a number). Anchor absent in the module — the stack has no own form of the rule; the role takes the core rule.

## Direction module

A `kind: "direction"` module — what all tasks of one area share, not tasks of any area (the core is the process of any task). For server development — `backend`: service architecture (the five layers are inviolable — section «Rule override»), server patterns and security measures, server checklist items and tags.

- **Connection.** No `detect`, no `default`: it comes with a stack that stands on it via `requires` (`go` → `backend`); a direction may stand on a shared direction (`requires`) — the shared one is earlier in the chain. Project without a stack module or area without code — a line in `.jdi/modules.json` (or a question at task start). Several directions per project (monorepo server + client) — each chain has its own.
- **Own slots.** The direction declares them in the manifest; the core does not know them:

  ```json
  "declares": {"area.result": {"kind": "file", "assembly": "replace",
                                "about": "area result forms", "missing": "above: ask the user for the form"}}
  ```

  `kind`, `assembly` — as in «Slots», `about` — contents, `missing` — what to do without it. The name is not a core slot or another direction's slot. Filled by modules with the direction in their chain and by the organization module (only `layers` assembly and `org.*`, as with the core); `slots.py` adds them to the core slots in the chain's table.
- **Core slots** the direction fills like any module: checklist, tags, security (`layers` assembly — first layer).
- **Task chain** — slot `chain`, steps and verification levels — `core/contract.md`, «Task chain».
- **Own roles** — slot `roles`: `skills/<name>/` (with `SKILL.md`) and `agents/<name>.md` in the module folder; the name is not a core role, skill or agent. A chain step with an own role runs its agent, so a chain role has an agent. `install.sh <project>` copies them into `<project>/.claude/skills` and `.claude/agents` next to core roles (`--link` — symlinks), `--remove` removes them (`tools/install/install.py`).
- <a id="core-on-demand"></a>**Core roles on demand** — a core role not every project needs carries `install-when:` in its `SKILL.md` frontmatter: `chain <step>` — installed when a project module's `chain` slot names the step (`jdi-critic`), `slot <name>` — when a project module fills the slot (`jdi-mr` — `host.threads`); its agent of the same name follows it; `install.sh --update` removes a copy no longer needed (`tools/modules/manifest.py`, `role_needed`).
- **Core reference to a direction rule** — by slot, not path: "slot `architecture` (`layers`), «Section»" (a `map` slot — key in parentheses), "direction checklist (slot `checklist`, `#anchor`)", "direction tags (slot `review.tags`)", "direction measures (slot `security`, `#anchor`)". Development slots: `architecture` and `patterns` (maps: topic → file) are declared by the shared software direction with common topics (`patterns` — `code-*` keys: errors, config, logs, external calls, tests…), directions on it add topics; the `backend` module has server `patterns` topics, the stack layer layout (`structure.layers`, `structure.layer-contents`, `structure.registration`, `structure.migration-map`), service agreements for the organization module (`org.service`, `org.api`) — `backend` manifest, field `declares`. A key in a core text names the server topic; a direction may keep the same topics under its own key prefix (a web client — `web-*` keys: `web-layers`, `web-data`, `web-state`; patterns `web-forms`, `web-performance`…) — a role reads the topic of its project's direction.
- **Template** — `modules/_template/direction/` (`modules/_template/direction/README.md`).
- **References.** A direction does not reference by path the modules standing on it; a stack references the direction by its chain path (`../backend/…#anchor`).

## Organization module

A `kind: "org"` module — company agreements shared by all stacks of its projects: branches and commits, MR acceptance and review, approval before code, service must-haves, API format, text language. One or none per project, connected **only by the project list** — no `detect`, no `default` (files do not tell the organization). Two in the list — error: `slots.py` does not build the table until one is removed. `slots.py --write` adds it with `--org <name>`, `install.sh` asks.

- **Place.** Last in every project table, before project rules: core → language → SDK → organization → project. Its layer (`review.tags`) is added last — on conflict with stack modules the organization wins. `requires` is empty.
- **Slots.** Own — `org.*` (`replace` assembly; unavailable to other module kinds; `org.*` declared by a direction — `org.service`, `org.api` in `backend` — the organization module fills even without the direction in the chain); of the rest — only `layers` slots, never a stack "replace" slot (reference example, layout, analyzers, SDK). A core rule marked "overridable by a module" it overrides via `overrides`, like a stack module.
- **References.** The organization module does not reference stack modules by path — it mentions a stack rule by slot (`checklist`, `review.tags`). The core and stack modules reference it only by slot `org.*`, not by path: another company has its own module.
- **No module** — roles work by core rules (the "missing" column of `org.*`).

An organization's module is made from `modules/_template/org/` (`modules/_template/org/README.md`) and lives in the organization's repository. Folders `modules/_*` are templates, not modules.

## Hosting module

A `kind: "host"` module — how roles get an MR (MR in GitLab, PR in GitHub; "MR" in the core), its threads, reply in a thread and publish review findings: hosting CLI and API. What to do with them — in the core (`approaches/process/review.md`, `--mr`; `approaches/process/mr-threads.md`); thread fields the module returns — `approaches/process/mr-threads.md`, «Thread».

- **Choice.** Zero or one per project. `detect` sign — a hosting file in the root or `.git/config` with its domain; own-domain hosting without a sign — a line in `.jdi/modules.json`. A project with a list has no detection: connected by a line in the list; `slots.py` hints if the sign is found but the module is not listed. Two hosting modules in a table — "replace" slot collision: `slots.py` does not build the table until one is removed.
- **Slots.** `host.*`, a slot per operation — by anchor in one module file, and stops `guard` (section «Stops file»); `host.*` slots are unavailable to other module kinds. `requires` is empty.
- **No module or operation** (no CLI, not authorized) — the role follows the operation's "missing" column and tells the user.

An own hosting module — from `modules/_template/host/` (`modules/_template/host/README.md`).

## Tracker module

A `kind: "tracker"` module — a task tracker (Jira, YouTrack, GitLab issues): how roles read a task given as a tracker key, how a result file becomes issues (slot `tracker.publish`), and the knowledge of the tracker's API and objects for any work with it (reports, integrations, a tracker of your own). It belongs to no direction: connected to a project of any direction, it does not change the task route.

- **Choice.** Zero or one per project, connected by a line in the project list (or the installer's extras step). A stack that needs the tracker's data (team reports of `data`) lists it in `requires`.
- **Slots.** `tracker.*` and stops `guard` (section «Stops file»: writes to the tracker — only on the user's «yes»); `tracker.*` slots are unavailable to other module kinds. `requires` is empty.
- **No module** — a task given as a key: ask the user for the task text (or a link the role can open); the tracker is not called by guessing its API.

## Tool module

A `kind: "tool"` module — a capability not tied to one area: a program and its rules any task, direction or module may use (`pdf` — a document for people from a spec; `report` — the base of any report). It does not change the task route and has no chain.

- **Choice.** Connected by a line in the project list (the installer's extras step, `--extras`) or by `requires` of a module that stands on it (`audit` → `report` → `pdf`): the chain brings it. No `detect`, no `default`.
- **Slots.** Own — declared in `declares`, named `<module>.<what>` (`pdf.render`, `report.base`): a role reads them by slot like a direction's; core «layers» slots too (`guard`, `review.tags`). `requires` — tool modules only.
- **On it.** A module of another kind that builds on it (a report kind on the base, a module that renders a document) lists it in `requires` and references its files by path like any chain module; the core and a module outside its chain — only by slot.
- **No module** — a slot's «missing» says what a role does (Markdown only, no PDF).

## Module packs

A pack — a repository of modules outside the framework (a company's own stacks and organization module): `pack.json`
(`name`, `version`, `contract`, `framework`, `modules`) and `modules/<name>/`
(the usual module folders). Connected per project: `install.sh --pack <folder or git URL> <project>`
(`tools/install/packs.py`) — for the run the pack's modules join the wizard lists (a module the framework also has — the
pack's one); the chosen ones are **copied** into `.jdi/framework/modules/<name>/` like framework modules: the project
works without the pack folder, on any machine. Written: a list line `{"name": "<module>", "pack": "<pack>"}` (no path),
the source — field `packs` of `.jdi/settings.json` (committed: a git URL works for the whole team; a local folder — only on
that machine), the pack version and its modules — field `packs` of `.jdi/framework/VERSION`. A connected pack stays saved though none of its modules is chosen;
`--drop-pack <name>` disconnects it (its modules unselected first). `--update` fetches the saved
source again (a git URL — cloned into a temp folder for the run). Compatibility — by the module's and `pack.json`'s
contract (paragraph «Contract version»); a list line of a pack with no source — stop before the wizard, nothing changes.
A pack is not linked (`--link`). An own module of the project (`source` — a folder inside the project) stays in place; a
module outside the project is refused — connect its folder as a pack.

## Stops file

Stops before action (`core/contract.md`, «Stops before action») are data, not code: the core keeps its own in `core/guard.json` (Git, «Database actions», adding a dependency, personal data — `SELECT *` without `LIMIT`, secrets — `core/principles.md`), a module — in the `guard` slot (its stack's migration commands, editing dependency code, writing to hosting). Any module kind may fill the slot; stops are collected from all project modules and their chains. File:

```json
{"rules": [{"id": "git-push", "tool": "Bash", "command": "^git(?:\\s+-C\\s+\\S+)*\\s+push\\b", "decision": "ask", "reason": "…"},
           {"id": "php-dependency-source", "tool": "Edit", "path": "(?-i:^vendor/)", "decision": "deny", "reason": "…"}]}
```

- `tool` — `Bash` (field `command` — regex over the shell command, incl. in the IDE terminal; or `line` — over the whole unsplit line, for pipelines; or `write` — over each path the command writes: a redirect target outside quotes, `tee`, `cp`/`mv`/`ln` target, from the project root; a heredoc body and a quoted argument with `;&|()` are blanked, except a `sh -c` script, `$(…)` and a heredoc fed to a shell), `Sql` (field `query` — over a query the runtime executes itself, without a shell client), `Edit` (any file edit, incl. by patch and by command — `>`, `>>`, `tee`, `touch`, `mkdir`, `mv`, the target of `cp` and `ln`; field `path` — over the path from the project root, outside the project — over the full path) or `Tool` (field `name` — over the tool name, MCP tools included: Claude Code `mcp__idea__x`, opencode `idea_x`). Optional `agent` — regex over the subagent name (`jdi-review`): the stop applies only in it (and in a session started with this agent — `claude --agent`), not in a normal session. A command argument that is a symlink: the `command` rule also sees the path it points to. Case-insensitive; `(?-i:…)` — case-sensitive. `command` is checked on each simple command of the line separately — the runtime hook splits the line by `;`, `&`, `|` and newline outside quotes, strips wrappers (`sudo`, `env`, `time`, `xargs`, `VAR=…`, `{`, `then`, `do`…) and the program path (`/usr/bin/git` → `git`), unwraps `sh -c '…'` and a command in a container (`docker exec`, `docker compose exec`); `^` — start of a simple command: this tells a command from its mention (`grep 'git commit'`). Optional `shell` — regex over the name of the shell the runtime runs commands in (`$SHELL`, e.g. `^zsh$`): the stop acts only in it.
- `decision` — `ask`: the action only after the user's "yes" in the runtime prompt, every time; `deny`: not executed, the role gets `reason` and fixes the action. Several match — `deny` wins.
- `reason` — what is violated and where the rule is: read by the user and the role.

The manifest check (`tools/modules/check.py`) parses the stops file: fields, kind, regexes.

## Rule override

A module only adds to or tightens rules of the core and of its chain's modules. It may cancel or weaken only a rule declared overridable: anchor `<a id="…"></a>` and, on the same line, "overridable by a module". A rule with [SECURITY] is never overridable — weakened only by editing the core or the direction. The direction's architecture (`backend` — five layers and dependency direction, slot `architecture` (`layers`)) is overridable only where declared. A chain module's rule (direction, language, framework) — same way: anchor and mark in the module where the rule is written.

A module declares an override in the manifest: `"overrides": {"<core file>#<anchor>": "<own file>#<anchor>"}`, for a chain module's rule — `"<module>:<its file>#<anchor>"`. At its own anchor — the replacement and the reason. `tools/modules/check.py` verifies: the module is from its chain, the anchor exists, the rule is marked "overridable by a module", its line has no [SECURITY]. `slots.py` prints the chain's overrides under the slot table: the role codes per the override, the reviewer does not count it as a violation. Example — an SDK module's exception "the repository interface in the domain returns an Eloquent model": it lives in that SDK module (`"backend:architecture/layers.md#domain-no-infra"`), and the `backend` direction declares the rule "the domain does not depend on Infrastructure" overridable.

## Slots

Value kinds: `file` — path or list of paths, optionally with `#anchor`; `map` — object "key → path"; `commands` — list of shell commands; `markers` — list of strings. "Missing": **error** — the module is rejected (in a project without a stack module — "by the project", `core/contract.md#no-stack`); **above** — the role takes the core rule; **skip** — the step is not done, and this goes into the result.

| slot | kind | assembly | contents | missing |
|---|---|---|---|---|
| `checklist` | file | layers | direction and stack checklist: hard rules, one line each with mark E/W/I | error |
| `structure` | file | layers | layers, paths, layer contents, new module, tests; the layout (paths, new module, tests; layers and layer contents — direction slots) the role takes from `structure.*` slots — they are "replace": the layout is set by the most specific module of the chain (language and framework — layout without SDK, SDK — its own) | error |
| `structure.paths` | file | replace | directory tree and file paths | skip: form after a neighbouring project module |
| `structure.new-module` | file | replace | new module checklist | skip: form after a neighbouring module |
| `structure.sample` | map | replace | the etalon's sample module for the skeleton generator (`tools/gen/gen.py`): `{"root": "examples/<service>", "module": "<domain>/<module>", "name": "<TypeName>", "format": "<formatter>"}` and the stack's conventions — `package` (package file and how to read it), `import`, `stamp`, `sorted`, `generated` (`tools/gen/gen.py` docstring) — the etalon is the template | skip: the module is written by hand |
| `structure.tests` | file | replace | test layout | above: `approaches/process/testing.md` |
| `structure.rebuildable` | markers | layers | name globs of rebuilt outputs (a build folder, compiler state: `dist`, `*.tsbuildinfo`): a copy's untracked file under such a name is not lost when it is removed (`parallel.py cleanup`); the core keeps interpreter and OS leftovers (`__pycache__`, `.DS_Store`) | skip: such files block `cleanup` — listed as would-be lost |
| `conventions` | file | layers | numbered stack conventions | skip |
| `style` | file | layers | code formatting | above: `core/style.md` |
| `security` | file | layers | direction measures and tags («Security tag catalog», «Measures by topic»; first layer), signs in stack code («Signs in code»), «Measures by layer», «Audit perimeter»; process, level rules, measures of any development — core `approaches/process/security.md` | above: `approaches/process/security.md` |
| `review.tags` | file | layers | direction and stack tag catalog with levels; a module's own tags — their report names in `tag-names.json` next to it (`tools/findings/tag-names.json`, «about») | above: `approaches/process/review-tags.md` |
| `review.checks` | file | layers | order of the stack's review checks | skip |
| `sdk.capabilities` | file | replace | map "task → SDK package/class" | skip: plain-language project |
| `sdk.lookup` | file | replace | how to find what the SDK already has: version, reference, docs | above: dependency sources in the project |
| `sdk.topics` | map | replace | SDK rules by layer and topic: "topic → file" | skip |
| `sdk.topics-guide` | file | replace | which `sdk.topics` topic to read when (new module, new service, Command/Query…) | skip: topic by key |
| `sdk.version` | file | replace | where the SDK version comes from and whether to ask | skip |
| `sdk.reference` | file | replace | SDK API reference by version and official docs | above: dependency sources in the project (`vendor/`, module cache) |
| `sdk.ref-build` | commands | replace | building the reference for the project's version | skip |
| `sdk.helpers` | file | replace | helper search order: SDK → project → new | above: `core/style.md`, «Repeated handling — one helper» |
| `sdk.upstream` | file | replace | where to propose extracting shared code | skip |
| `sdk.self` | markers | replace | signs "the project is the SDK package itself" | skip |
| `sdk.self-rules` | file | replace | rules for a task in the SDK package | above: `approaches/process/git.md`, «Task in a library package» |
| `example` | file | replace | reference example and README map "file → rule" | skip: form after a neighbouring project module, "no reference example" in the result |
| `lint` | commands | replace | analyzers of framework rules | skip: "not run", checklist by eye |
| `lint.engine` | map | replace | analyzers for `tools/lint/lint.py`: "name → file"; name — stack (first `lint.py` argument) or a profile (`lint.py` picks the most specific profile of the stack among the project's modules); for the first chain module with the slot the file is the stack engine Python module (`run`, `finished`, for a config generator — `render`), for modules further along the chain — a profile (framework, SDK module) the engine takes by name (`lint.load`); next to the file — `RULES.md`, the module's rule table (format — `tools/lint/RULES.md`); engine and profile have an optional `SILENCE` attribute, a profile for suppressions in the diff (fields — `tools/lint/diff_silence.py`); an engine's optional `layers(a, project)` — its layer rules alone for `lint.py --layers` (slot `layers.check`) | skip: `lint.py` with this stack — launch error, profile missing — engine rules only, the rest — by eye |
| `layers.check` | commands | layers | the stack's program check of layers and domain boundaries — the same rules its development run builds, one implementation (`tools/lint/lint.py <stack> <project root> --layers` — the engine's `layers` hook; a direction's own checker with its flag); static: no code of the project runs, nothing is written into it (a folder of `untrusted_code` too); `--no-install` appended — no downloads (a tool not on this machine — not run); output — the first finding lines and «… N more» (`--all` appended — every one: a system audit), findings `file:line: message (tag) 🪪 <tool>:<rule>`, the last line `layers: ran (<tool>); findings: N` or `layers: not run — <reason>` (layout not recognized, tool missing), exit 0 — clean, 1 — findings, 2 — not run; run by a system audit per component; required for the full level of a stack whose chain has `structure.layers` or `structure.layer-contents` (`tools/modules/check.py`) | skip: layers by eye, the reason in the result |
| `format` | map | replace | formatter of the check run's files before the checks: «glob of the file name → command», `<files>` — the run's files of that glob from the check root (`tools/selfcheck/selfcheck.py`); the form is fixed, not reported; the check commands keep verifying it | skip: the form — by the check commands |
| `verify.commands` | commands | replace | build, tests, stack linter; for a direction without a stack — program check of the result (`<key>` — task key) | above: `verify.commands` of the project list (commands from `Makefile`, `package.json`, `composer.json` or README), otherwise "not run"; with a stack module — the project list's commands run as side checks for a listed direction's folder (`selfcheck.py`) |
| `verify.affected` | commands | replace | selecting what the change affects: stdin — changed files, stdout — JSON `{"full", "reason", "commands"}` (`tools/selfcheck/selfcheck.py`); a direction next to a stack — picks its side checks (env `DF_VERIFY_COMMANDS` — the commands to pick from; a picked command — `{"from", "cmd"}`, the part named by `from`); a direction without a stack — not used | skip: full run of `verify.commands` (side — the whole side set, with a warning) |
| `verify.build-errors` | markers | replace | regexes over a failure line marking a build or compile error (not a test result): while a planned break of `plan.md` is open, such a failure in a file the run does not own is «expected» (`tools/selfcheck/selfcheck.py`) | skip: only failures in the fixing task's files are expected |
| `verify.failures` | markers | replace | regexes of a failure line in stack command output (test, package, `file:line: message`); groups — failure name (`tools/selfcheck/selfcheck.py`) | skip: failure — only by the command's exit code |
| `verify.integration` | commands | replace | integration tests not in `verify.commands` (Go — build tag); `<integration p>` — `selfcheck.integration_p` of `.jdi/settings.json` (1); `DF_INTEGRATION_TIMEOUT` — the `-timeout` selfcheck sets (`selfcheck.integration_timeout`, else by the history of green runs; the command keeps a default for a manual run); `./...` — target the affected selection replaces with affected packages (`selfcheck.py --integration`) | skip: integration tests are part of `verify.commands` |
| `verify.integration-files` | markers | replace | regexes over a file's content: a matching file is built only by the integration run (Go — the build tag); the gate needs an `--integration` run on it too (`tools/selfcheck/selfcheck.py gate`) | skip: such files are not told apart — the plain run's gate covers them |
| `verify.integration-env` | names | replace | environment variables the integration run needs (Go — `TEST_DATABASE_URL`): one the project's code reads but the environment leaves empty — `selfcheck.py --integration` does not run the tests and says what to set («not run», not a red run) | skip: no check — tests fail or skip on their own |
| `verify.integration-services` | names | replace | environment variables with a service address (a URL or `host:port`: test DB, Redis); one set but not accepting a TCP connection in 2 s — `selfcheck.py --integration` does not run («not run», the service named) | skip: a stopped service — every test fails on «connection refused» |
| `plan.shared-files` | names | replace | shared files of a code package that tasks of one wave need (Go — `errors.go`, `enum.go`, `dto.go`): `plan.py check --project` notes a task creating a file in a package whose shared files no plan task owns, and a task naming constants (SQL too) or errors for a package whose file for them (an entry's comment `# constants` / `# errors`) only earlier tasks own, the file not in its files (`approaches/process/planning.md`, «Package contract») | skip |
| `plan.contract-types` | names | replace | files of a package's types a contract's port or DTO references (Go — `entity.go`): `plan.py check --project` notes a task creating one after the task owning the package's shared files (`approaches/process/planning.md`, «Package contract») | skip |
| `verify.test` | commands | replace | one named test (`<test>`; its folder `<test dir>`, file `<test file>` — from the project root), all levels: the bug test before and after the fix (`selfcheck.py prefix`; the module — by the test file) | skip: the check before the fix — "not run" |
| `verify.passed` | markers | replace | regexes of a passed or built test package line (Go — `ok <package>`); group — the package: all failures of a `--files` run «expected» (planned break) and the run's own test package without one — «not run», not green (`tools/selfcheck/selfcheck.py`) | skip: no such check |
| `verify.durations` | markers | replace | regexes of a test package's (file's) time line, named groups `pkg` and `sec` or `ms` (Go — `ok <package> 12.3s`, vitest — `✓ <file> (N tests) 45ms`): a run part keeps the slowest packages (`pkgs`), «checks slow down» names the 3 grown most since the time base (`approaches/process/testing.md#check-budget`) | skip: the signal gives one number, no packages |
| `verify.stand` | commands | replace | a stand script taking `--project <dir>`: copies a project not mounted into the container onto the stand's dependencies, prints `stand dir: <dir in the container>`, exit 3 — they do not fit the project (`selfcheck.py --container`) | skip: not mounted — "gates not run" |
| `verify.skipped` | markers | replace | regexes of a skipped-test line (no DB, no env variable); groups — name or count (`tools/selfcheck/selfcheck.py`) | skip: a skipped test is invisible — "green" without a caveat |
| `verify.env` | markers | replace | environment tools for the precheck | skip |
| `verify.install` | commands | layers | installing the dependencies a change brought: run in the copy root, stdin — the changed files (a new copy — all its tracked files); does nothing when no lock file among them; exit 0 — installed or nothing to do (`parallel.py` `setup`, `merge`, `merge --recheck` — before the full check) | skip: dependencies resolve themselves at build time (Go modules, …) or the user installs them |
| `verify.test-db` | commands | replace | a program stage's own test DB (`parallel.py setup`): `<project root>` — the main copy, `<folder>` — the stage copy, `<stage>` — its name; writes the copy's test env file with a DB name of the stage, prints the name and the create command; `--create` appended — creates that DB (a DB action: only on the user's «yes») | skip: stages share the main copy's test DB — the user sets one per copy |
| `machine.cache` | commands | layers | a build cache of the stack shared by every copy on this machine: stdout — one JSON line `{"path", "clean"}` (its folder, the command that empties it); `parallel.py watch` — over `parallel_watch.cache_gb` an event offering the clean on the user's «yes», never cleaned by itself | skip: the cache grows unwatched |
| `test.guide` | file | replace | how to write tests on the SDK | above: `approaches/process/testing.md` |
| `test.ui` | file | replace | UI autotests | skip: UI tests are not written |
| `test.coverage` | commands | replace | test coverage of the repository in a system audit (`/jdi-audit`, `coverage` phase — only a repository the user let run code): run in the project root by `sh -c`, the last stdout line holds the total percent `NN.N%`, exit 0; files it writes — temporary, outside the project | skip: «coverage not measured» |
| `test.coverage.docker` | commands | replace | the same coverage in a container (`audit.py coverage --docker` — a repository the user let run code only in a container): the command runs the repository's tests in Docker itself — dependencies fetched without running the repository's code, the tests without network, the repository mounted read-only (PHP `vendor/` — installed into the clone); also under `audit.py coverage --run` when the modules have no `test.coverage`; `--host-deps` appended — dependencies by the host's tools (`audit.py coverage --host-keys`); the last stdout line — `NN.N%`, exit 0 | skip: «coverage not measured» |
| `ui.app` | commands | replace | how to start the app for a visual check: stdout — one JSON line `{"start", "cwd", "url", "ready", "timeout"}` (start command, its folder from the project root, app URL, URL or path answering when ready, seconds to wait); a field unknown — left out; `ui_app` of `.jdi/settings.json` (same fields, plus `stand` — the project's stand URL) overrides it field by field | skip: the slot `ui.look` command needs `--url` |
| `ui.look` | file | replace | visual check of screens: when a role runs it and its command — starts the app by `ui.app`, opens pages or a step scenario at several widths in a clean headless browser, saves screenshots the role reads, prints mechanical findings; exit 0 — none, 1 — findings, 2 — not run with the reason | skip: «not visually verified» in the result (slot `ui.done`) |
| `design.questions` | file | replace | stack questions before code: `design.md` section and when to ask | skip |
| `design.roles` | markers | replace | roles of the UI design step after the analyst, in order — own roles of the module (`skills/jdi/SKILL.md`, Phase 1; results `ux.md`, `ui.md`, `design/` of the task) | skip: no design step — mockups come from the user or the task has none |
| `module.selfcheck` | commands | replace | module check: reference example clean, analyzer proofs | error for the full level |
| `ab.task` | file | replace | A/B task on the stack | skip A/B for the module |
| `chain` | markers | replace | direction task step chain: `role` or `role:level` (`core/contract.md`, «Task chain») | above: `/jdi` chain |
| `project.doc` | file | layers | sections of `AGENTS.md` the direction adds to the common ones (`approaches/process/project-doc.md`, «Sections»; line format there) | skip: common sections only |
| `agents.bridge` | markers | layers | for a runtime that does not read `AGENTS.md` by itself: `<file>: <line>` — a project file that must hold the line loading it (Claude Code — `CLAUDE.md: @AGENTS.md`; `tools/project/doc.py`) | skip: the runtime reads `AGENTS.md` |
| `roles` | file | layers | module's own roles: `skills/<name>/` and `agents/<name>.md` (section «Direction module», "Own roles") | skip: core roles only |
| `guard` | file | layers | stops before action: commands and paths on which the runtime asks "yes" or stops (section «Stops file») | skip: core stops `core/guard.json` |
| `runtime.ops` | file | replace | runtime operations: separate context, background, question to the user, restart, hook | error for `runtime` |
| `runtime.install` | commands | replace | installing the runtime into the project: hooks, stops, permissions; `<action>` — `install`, `uninstall` or `check` (read-only: installed and current, hooks answer test inputs; exit 1 — not) (`tools/modules/runtime.py`, calls `install.sh`) | skip: stops before action and gates rest only on role text |
| `runtime.context` | commands | replace | session context size: stdout — one JSON line `{"tokens", "window", "session", "calls", "compacted"}` (window unknown — `null`; optional `"truncated": true` — the model server cut the prompt: overflow, restart); `--session <ID>` appended — that session, else the project's newest main session; called by `tools/usage/session.py context` | skip: restart by counter (`approaches/process/role-chain.md`, «Session restart») |
| `runtime.usage` | commands | replace | task spend by agent and stage: `<key>` — task key, `--task-kind`, `--size` appended; writes `docs/tasks/<key>/usage.md` and metrics journal rows in the format of `tools/usage/usage.py` (cost of a non-Claude model — "n/a"); called by `tools/usage/session.py spend` | skip: "spend not measured" |
| `runtime.spend-window` | commands | replace | spend of all the runtime's sessions on this machine in the last N hours: one JSON line `{"hours", "cost", "tokens", "sessions", "top"}` (`<hours>` substituted; `approaches/process/parallel.md`, «Watch») | skip: `status` prints no spend line |
| `runtime.launch` | commands | replace | start a session of the runtime in another folder with a prompt file, in its own window — always a fresh session (a restart over the context threshold — the same with the restart prompt file); `--continue` — reopen the folder's last session (a crashed one) (`approaches/process/parallel.md`, «Order», item 4) | skip: the user starts the stage session in the folder with the prompt file |
| `runtime.session-state` | commands | replace | the runtime's session in a folder: stdout — one JSON line `{"alive", "pids", "session", "idle_min", "busy", "agents_running", "waiting_permission", "pending_tool", "pending_id"}` (`<folder>` substituted; busy — a transcript or an agent changed within 3 min, or a tool call still within its limit; waiting_permission — a tool call waits in the window, pending_id — that call, each wait reported once); called by `tools/parallel/parallel.py` `launch`, `restart`, `status`, `watch` | skip: watch and restart judge by the stage's files and ask the user |
| `runtime.session-self` | commands | replace | the calling session: stdout — one JSON line `{"session", "runtime_pid"}` (unknown — null); `tools/parallel/parallel.py watch` records it in its lock and takes over a watch whose session was replaced in the same runtime process or whose runtime ended | skip: a running watch is never taken over — the user stops it |
| `runtime.request` | commands | replace | the runtime's fixed part of every model request in the project: stdout — one JSON line `{"base", "tools", "mcp", "skills", "other"}` (tokens; optional `"load"` — role text the runtime loads once per `/jdi` besides the rules: its command body, a second copy of the skill), `"server_models"` (`native` or `gateway`: a server model needs a gateway), `"address"` (`env` — the runtime reads a server model address only from `JDI_MODEL_<NAME>_URL`), optional `"shrink"` (how to cut the fixed part, printed with an overflow), `"mcp_load"` (how MCP tools load: `deferred` — names only, or `upfront (<reason>)`), `"mcp_upfront"` (full tool schemas, counted for a server model — `provider: openai-compatible` — when `mcp` is deferred); MCP — what every agent of the project sees, agent-level switches do not count; called by `tools/models/models.py check` and `tools/context/pack.py orchestrator` | skip: the request estimate counts only rules and output |
| `runtime.roles` | markers | replace | project folders the runtime reads role copies from (directories ending in `skills` or `agents`); `tools/install/install.py` copies the corresponding core and module roles there | skip: no role copies — the runtime installs its own (`runtime.install`) |
| `runtime.local` | markers | replace | the runtime's local project files, not committed (Claude Code — `.claude/settings.local.json`: permissions, hooks): `parallel.py setup` copies them from the main copy into a new stage copy where absent | skip: a stage copy starts with the runtime's defaults — permission prompts in its window |
| `mcp.servers` | file | layers | MCP servers the module needs: JSON `{"<name>": {"url": …}}` (HTTP) or `{"<name>": {"command": [...]}}` (local), optional `"schema_chars"` — size of its tool schemas, `"tools"` — tool count, `"instructions_chars"` — server instructions (`runtime.request`: schemas loaded upfront, names and instructions deferred); the runtime that can writes them into the project config on `runtime.install`, removes on uninstall | skip: set up by hand per the module README |
| `runtime.metrics` | commands | replace | model speed per request and agent from the gateway or server log: stdout — JSON lines of metrics log fields (`tps`, `prompt_tps`, `ttft_ms`, `mem_mb`, `provider`; server response parsing — `tools/models/metrics.py`) | skip: speed metrics — "n/a" |
| `model.cards` | map | replace | model cards: "model name → JSON file" (window, tools, task limit, rules whole or as a pack, roles; fields — `tools/models/models.py`); name — as written in the project config `.jdi/models.json` (`approaches/process/models.md`) | skip: no model config — all roles on the runtime model |
| `model.default` | file | replace | runtime module: the models config (`.jdi/models.json` form) a project without its own runs on — `models.py` `check`, `show`, `pick`, `next`; used only when every project runtime fills it; the installer writes it into a new project (`approaches/process/models.md`, «No config») | skip: no model config — all roles on the runtime model |
| `task.context` | file | layers | how to fill the code part of a technical task from the project code: affected modules, entry points, data; filled by a development direction, read by a task writer of any direction from that chain's table | skip: take it from another table of the project (a development chain); none there — no code part from the code |
| `chain.system-step` | markers | replace | a step for a direction chain without `code` when its subject is a future system (own storage, contracts or events with other systems, integrations): `role:mode`, inserted right after `analyst` before the questions when `requirements.md` says `Subject: system` (`approaches/process/role-chain.md#system-step`); filled by a development direction, read by the analyst of any direction | skip: take it from another table of the project (a development direction); none there — no `Subject` field, no step |
| `map.build` | commands | layers | project map parts: the command writes its part's JSON to stdout per the schema in `tools/map/README.md`; `tools/map/map.py build` merges the chain's parts from general module to specific | skip: Grep/Read |
| `nav.code` | file | replace | code navigation via IDE | above: `approaches/process/code-navigation.md`, Grep/Read |
| `tracker.issue` | file | replace | a task given as a tracker key or link: the command reading the issue into the task folder (`docs/tasks/<key>/issue.md`) and its fields | skip: ask the user for the task text |
| `tracker.publish` | file | replace | a ready result file → tracker issues (a task, an epic with children, links), and a task's result back to its issue (a comment, a status — `approaches/process/role-chain.md#tracker-result`): a plan first, the write on the user's «yes»; any direction may publish its result, the tracker module names the forms it takes | skip: the result stays a file the user passes on |
| `backlog.source` | file | layers | a reader of a direction's result form for the project backlog (`tools/backlog/backlog.py import`): a Python module with `rows(path)` → items (`id`, `type`, `title`, `level`, `part_of`, `depends`) or None for a file not of its forms; read by Phase 7 of any chain (`approaches/process/role-chain.md#backlog`) | skip: the form is not imported; «Deferred» and findings outside the change still go to the backlog by `backlog.py add` |
| `tracker.api` | map | replace | the tracker's API and objects: "topic → file" (access, requests, search, fields, writes; objects and workflow; snapshots) | skip: the tracker — only through what the user gives |
| `host.mr` | file | replace | MR by number or link: number from the link, source and target branches, author, last commit, link, title | skip: `/jdi-review --mr` — ask the user for the MR branch and target (target not named — slot `org.git`, no slot — the main branch); `/jdi-mr` stops |
| `host.threads` | file | replace | MR threads in core fields (`approaches/process/mr-threads.md`, «Thread») | skip: `/jdi-mr` stops, `/jdi-review --mr` — without the block of open reviewer comments |
| `host.reply` | file | replace | writes into an MR: a thread reply; review findings — a thread on each finding's diff line, the rest one general comment, own earlier threads not repeated, a plan without writing first | skip: replies stay drafts in the document, review findings — in the report file |
| `org.git` | file | replace | branches, branch flow, commit format, tracker key | above: `approaches/process/git.md` |
| `org.review` | file | replace | MR acceptance for review, approvals, comment prefixes, mapping others to them, the class of each (`approaches/process/mr-threads.md`, «Prefix») and correspondence to finding levels, disagreements | skip: comments — by core finding levels |
| `org.prefixes` | markers | replace | `prefix=class` (class — `blocking`, `suggestion`, `question`, `praise`), incl. other prefixes mapped onto the agreement's set; read by the hosting module's thread export (`approaches/process/mr-threads.md`, «Prefix») | skip: class `none` — by the comment's content |
| `org.approval` | file | replace | who approves before code and the organization's additions to the core list | above: `approaches/process/planning.md`, «Approval before code» — the user approves |
| `org.language` | file | replace | language of comments, client-facing errors, docs | above: `core/style.md`, «Language» |
| `org.tracker` | file | replace | the organization's tracker process: issue types used, link types, required fields per type, title prefixes, components, the label of model-created issues, boards and statuses | skip: tracker conventions from the task text and the user |
| `org.infra` | file | replace | the company infrastructure summary for the whole team — the form of `tools/systems/systems.py infra-write` (`--check` — without writing) (`approaches/process/systems.md#infra`) | skip: the machine summary (`systems.py infra-set`), none — roles go without it |

`module.selfcheck` and `ab.task` — maintenance slots: run from the framework repository (may point into its maintenance folder, absent from a project copy), `slots.py` does not print them to roles; any other slot does not point there (`tools/modules/check.py`). New slot: a row in this table (with kind and assembly) and a contract version bump; modules that fill it are fixed in the same commit. `tools/modules/slots.py` and `tools/modules/check.py` read the slot list from this table.
