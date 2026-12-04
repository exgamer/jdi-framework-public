# JDI — installation and setup

Overview of the framework — [README.md](README.md); tools and SDK references — [TOOLS.md](TOOLS.md).

## Requirements

`install.sh <project>` checks them for the chosen modules (wizard step «Requirements»): a table present / missing / old, and in a terminal — install per tool on «y» (brew on macOS); `--yes` or not a terminal — only the commands. Later or on a new machine: `./install.sh --doctor <project>` (`tools/install/doctor.py`; `--maintainer` — also the maintainer's). Lists — field `tools` of `modules/*/module.json`, `core/tools.json`, the maintainer's list (source repository only); the table is generated: `python3 tools/install/doctor.py --table`.

<!-- tools:begin -->
| Tool | Modules | Required | Why | Install (macOS / URL) |
|---|---|---|---|---|
| `python3` ≥ 3.9 (opencode ≥ 3.10) | core, data, jira, opencode | yes | install.sh and tools/ scripts; analysis scripts that reproduce the report numbers; issue.py (a task by key), publish.py (result → issues) and fetch.py (board snapshot); opencode session scripts (modules/opencode/spend.py) | `brew install python3` |
| `git` | core | yes | clone, task diffs, gates against the base branch | `xcode-select --install` |
| `gitleaks` | core | no | secret scan before a role hands in and before a commit (tools/guard/leaks.py); without it — the framework's own patterns | `brew install gitleaks` |
| `claude` | claude-code | yes | the Claude Code runtime | `curl -fsSL https://claude.ai/install.sh \| bash` |
| `codex` | codex | no | Codex CLI for projects opened from a terminal | `https://developers.openai.com/codex/cli` |
| `hadolint` | devops | no | Dockerfile rules (slot scanners, tools/scan/scan.py): changed Dockerfiles in lint, the whole repository in an audit | `brew install hadolint` |
| `checkov` | devops | no | misconfigurations of Dockerfile, Kubernetes, Helm, Terraform and CI (slot scanners, tools/scan/scan.py): changed files in lint, the whole repository in an audit | `brew install checkov` |
| `node` ≥ 18.0 | frontend | no | structure advice for a Feature-Sliced Design client — Steiger via npx (modules/frontend/lint/layers.py); layer imports are checked without it | `brew install node` |
| `npm` ≥ 8.0 | frontend | no | dependency audit and outdated check of an npm project (slots deps.audit, deps.outdated), the project's own checks | `brew install node` |
| `npx` ≥ 8.0 | frontend | no | the Vue and Nuxt checks (slot verify.commands) and Steiger | `brew install node` |
| `pnpm` ≥ 8.0 | frontend | no | dependency audit and outdated check of a pnpm project (slots deps.audit, deps.outdated) | `brew install pnpm` |
| `yarn` ≥ 1.22 | frontend | no | dependency audit and outdated check of a yarn project (slots deps.audit, deps.outdated) | `brew install yarn` |
| `docker` | frontend, go, php, python | yes | test coverage in a container in an audit (slot test.coverage.docker, modules/frontend/coverage.py); unused dependencies in an audit (slot scanners, knip — modules/frontend/lint/knip_scan.py); test coverage in a container in an audit (slot test.coverage.docker, modules/go/coverage.py); the project's PHP container: tests, phpstan, framework rules (tools/lint/lint.py php; the container — picked by lint.py php --setup); test coverage in a container in an audit (slot test.coverage.docker, modules/php/container/coverage.py); unused dependencies in an audit (slot scanners, composer-unused — modules/php/lint/composer_unused_scan.py); test coverage in a container in an audit (slot test.coverage.docker, modules/python/coverage.py) | `brew install --cask docker` |
| `glab` | gitlab | no | MR, threads, replies and review findings (/jdi-review --mr, /jdi-mr) | `brew install glab` |
| `go` ≥ 1.21 | go | yes | build and tests (verify.commands); 1.21+ fetches the go.mod toolchain itself | `brew install go` |
| `golangci-lint` ≥ 2.0 | go | yes | framework rules on Go code (tools/lint/lint.py go) | `brew install golangci-lint` |
| `gosec` | go | no | Go security rules over the whole repository in an audit (slot scanners, tools/scan/scan.py); development — inside golangci-lint | `brew install gosec` |
| `govulncheck` | go | no | known vulnerabilities the code reaches (slot deps.audit, tools/deps/audit.py) | `brew install govulncheck` |
| `swag` | gosdk-github | no | Swagger regeneration after an API change (review-checks.md, «Tools») | `go install github.com/swaggo/swag/cmd/swag@latest` |
| `intellij-idea` | idea | no | navigation by the IDE index: MCP server idea (modules/idea/README.md, «Setup»); without it — grep | `https://www.jetbrains.com/idea/download/` |
| `opencode` | opencode | yes | the opencode runtime (not in PATH — OPENCODE_BIN) | `brew install sst/tap/opencode` |
| `matplotlib` | pdf | no | charts in documents for people (modules/pdf); without it — a line in place of each chart | `python3 -m pip install matplotlib` |
| `chrome` | pdf | no | PDF of documents for people — headless Chrome/Chromium, Edge or Playwright's Chromium (modules/pdf; JDI_CHROME — a path); without it — HTML and Markdown only | `brew install --cask google-chrome` |
| `mmdc` | pdf | no | diagrams in documents for people — Mermaid into SVG by mermaid-cli (modules/pdf); without it — the diagram text and a line | `npm install -g @mermaid-js/mermaid-cli` |
| `composer` | php | no | known vulnerabilities of the lock file's packages on the host (slot deps.audit, tools/deps/audit.py) | `brew install composer` |
| `playwright` | playwright | no | running Python UI autotests (Playwright + pytest-playwright: the `page` fixture, `--browser`); TS tests use the project's own @playwright/test (npx playwright install chromium); the rules analyzer needs only python3 | `python3 -m pip install pytest pytest-playwright playwright && PLAYWRIGHT_SKIP_BROWSER_GC=1 python3 -m playwright install chromium` |
| `uv` ≥ 0.9 | python | yes | the project environment, tests (verify.commands — uv run), framework rules on Python code at pinned versions (tools/lint/lint.py python: ruff via uvx, mypy in the project environment), bandit in an audit (slot scanners) | `brew install uv` |
| `jscpd` | software | no | code duplication of 30+ lines (slot scanners, tools/scan/scan.py): changed files at review, the whole repository and between repositories in an audit; needs node | `npm install -g jscpd` |
| `trivy` | software | no | vulnerable packages and misconfigurations of Dockerfiles, Kubernetes, Helm, Terraform (slot scanners, tools/scan/scan.py): changed files at review, the whole repository in an audit; downloads its vulnerability database only with the network permission (scan.py --network, the audit's question), without it — offline on a cached database, none cached — «not run» | `brew install trivy` |
| `semgrep` | software | no | code patterns by the registry rules (slot scanners, tools/scan/scan.py): changed files at review, the whole repository in an audit; runs only with the network permission to fetch the rules (scan.py --network, the audit's question), without it — «not run» | `brew install semgrep` |
| `chromium` | ui-look | no | visual check of screens (look.py): Python Playwright and its Chromium | `python3 -m pip install playwright && PLAYWRIGHT_SKIP_BROWSER_GC=1 python3 -m playwright install chromium` |
<!-- tools:end -->

Not checked by the script: `bash`; Go — access to private SDK modules if the SDK module needs it (`GOPRIVATE`, key or token — its README); PHP reference examples (rule editing) — a Docker container with PHP >= 8.3 (an SDK module's example may need a registry token — its README); the FastAPI reference example (rule editing) — Docker (`modules/fastapi/py-check/run.sh`: a Python container with `uv`, Postgres; network on the first run); `glab` — authorized (`glab auth status` — state `not ready`); IDE — tested on IDEA 2026.2 (step 5).

## 1. Download and install

Before the first run only two are needed: **`python3` ≥ 3.9 and `git`** (macOS — `brew install python3 git`; Linux —
`sudo apt-get install -y python3 git`; Windows — in WSL). `install.sh` checks them first and says what is missing; the
rest of the table above it checks per chosen module.

```bash
git clone https://github.com/exgamer/jdi-framework-public.git ~/AIProjects/jdi-framework
cd ~/AIProjects/jdi-framework
./install.sh --ui [<project folder>]    # the installer page in the browser: projects, all settings, module packs, updates
./install.sh <project folder>           # into each project that needs /jdi: a copy; in a terminal — setup wizard
./install.sh --yes --lang en --directions product,docs <folder>   # no questions (scripts, agents)
./install.sh --update <project folder>  # update the copy from the clone (and the module list); --force — overwrite local edits of the copy
./install.sh --remove <project folder>  # remove the copy, roles, hooks, stops and the project map
./install.sh --doctor <project folder>  # machine requirements of the project's modules: check and install on «y»
```

For a first install from Codex, use `./install.sh --yes --runtime codex <project>`.
In Claude Code, use `--runtime claude-code`. The wizard detects stacks from
manifest markers at the root and up to three directory levels below it.
It skips hidden directories, dependencies, fixtures and ignored components.
An update preserves the selected modules.

| Flag | What |
|---|---|
| `--yes` | no questions: flags, else the current setup, else detect |
| `--lang L` | language of talk and task artifacts (`.jdi/settings.json`) |
| `--runtime a,b\|all` | environment: `claude-code`, `opencode`, `codex` or a combination |
| `--directions a,b` | directions (the whole list — it replaces the current one) |
| `--stack x,y` | stack per code direction (replaces only what it names) |
| `--model NAME --model-url URL` | local model: card name and server address (address — into `.jdi/models.local.json`, not git) |
| `--hybrid --local-roles a,b --cloud-model NAME` | hybrid: the listed roles on the local model, the session and the rest on the cloud card `NAME` (`sonnet`, `opus`, `haiku`) |
| `--role-models r=m,… [--default-model NAME] [--ladder a,b]` | cloud per role: the session and unlisted roles on `--default-model` (default `opus`), each listed role on its own cloud card (`code=sonnet,factcheck=haiku`), the escalation ladder cheap to strong (`human` added last; default `sonnet,opus`); with `--pick` — also the model per plan task |
| `--warn-line on\|off` | the red status line «no personal data, passwords or corporate information in the chat» in Claude Code, on by default (`off` — `"warn_line": false`); installed only when no status line of one's own is set (project or `~/.claude/settings.json`), otherwise a hint how to add it. The warning at every session start is always on (`.jdi/settings.json` `"chat_warning": false` — off) |
| `--pick` | cloud by plan task size: the ladder `sonnet → opus → human` with `"pick": true` — before each plan task `models.py pick` takes the first model whose card fits it (`approaches/process/models.md`, «Model per plan task»); on Claude Code — also the default: a new project gets this config without the flag |
| `--stats-dir DIR` | shared task statistics folder for all your projects (a cloud drive or a team git repository — shared between machines; into `.jdi/settings.local.json`, not git; `''` — off): after each task one line without code or task text; task estimates use it (`tools/metrics/estimate.py`) |
| `--extras a,b` | hosting / IDE / tests / tracker / design modules, tools, `ui-look` — visual check of screens, only by choice (the whole list; `''` — none); `pdf` and `report` are installed always — their names are skipped («always installed») |
| `--org NAME` | organization module (`none` — none) |
| `--cloud` | models: removes the model config — the runtime default applies (Claude Code — sonnet → opus by plan task size), a runtime without one — the environment's model |
| `--session-model` | models: every role on the environment's model — `.jdi/models.json` `{"mode": "session"}`, no runtime default, launches name no model (a gateway, Bedrock or Vertex with one model, no opus access) |
| `--ui [<project>]` | the installer page (`tools/install/ui.py`): local server on 127.0.0.1, opens the browser; the same steps as the wizard as one form, module packs, the shared statistics folder, update / requirements / removal, `git pull` of the clone; runs this script with the flags it shows (the form — `wizard.py --describe`); stops by itself 3 minutes after the last tab is closed (not during an install), or Ctrl+C |
| `--pack SRC` | a module pack — a folder or git URL with `pack.json` (repeatable): its modules join the wizard lists, the chosen ones are copied into the project; the source — `.jdi/settings.json` (`packs`), `--update` fetches it again (`core/modules.md`, «Module packs»); a connected pack stays saved though none of its modules is chosen |
| `--drop-pack NAME` | disconnect a saved pack (unselect its modules first) |
| `--update [--force]` | refresh the copy and the module list from the clone; with values — applies them without questions |
| `--remove` | removal (below) |
| `--doctor` | only the machine requirements of the project's modules: check, install per tool on «y» (`--yes` — commands only, `--maintainer` — also the maintainer's) |

`install.sh <project folder>` copies only what the project needs and installs the resume hook:

| Path | What |
|---|---|
| `<project>/.jdi/framework` | copy: `README.md`, `USAGE.md`, `GUIDE.md`, `INSTALL.md`, `TOOLS.md`, `core/`, `approaches/`, `regulations/`, `skills/`, `agents/`, `tools/` and the project's modules with their `requires` chains and the runtime module (whole, with reference examples); without maintenance files and other modules (a `/jdi-audit` workspace with `system.yaml` — every module but runtimes, hosts and organizations: the components' stacks are detected from the copy). Roles read rules from here (`{DF}`). `VERSION` — clone commit, modules, file hashes. `~/.claude/dev-framework` (the previous version, `/dev*`) is not touched |
| `<project>/.claude/skills/jdi`, `jdi-*` | copies of `skills/*` — commands `/jdi`, `/jdi-code`, …; modules' own roles — alongside |
| `<project>/.claude/agents/jdi-*.md` | copies of `agents/*` |
| `<project>/.agents/skills/jdi*` | JDI skills for Codex when its runtime is selected |
| `<project>/.codex/hooks.json`, `.codex/agents/jdi-*.toml` | Codex lifecycle hooks and role profiles. See the [Codex module](modules/codex/README.md) for trust and session restart |
| `<project>/.jdi/.gitignore` | local only: marks, metrics log, model addresses, local settings, map |
| `<project>/.git/hooks/post-commit`, `post-merge` | only for a project linked to an audit's system context (`systems.py link-audit`, `approaches/process/systems.md#context`): set again; a hook of its own is not touched |

The project's `.gitignore` is not changed: `.jdi/` and role copies can be committed (the team gets the same version) or ignored — your call; not ignored — the installer reminds you in one line with the command. `--update` shows changes by folder and overwrites the copy, then lists the [SECURITY]/[ERROR] analyzer rules new or tightened since the previous copy (only the project's modules; «changed» may be a rewording) with the command to count their debt — a full analyzer run you start when ready; their findings in old code are debt, not the next task's; a copy file edited in place (hash differs from `VERSION`) is not overwritten without `--force` — the update stops. A previous symlink installation becomes a copy on a normal run. With `--link`/`--maintainer` — symlinks to the clone, changes are visible at once.

Claude Code runtime: also a `SessionStart` hook in `<project>/.claude/settings.local.json` (personal settings, not in the repository): after `/clear` or in a new window it reminds the session of the framework's unfinished command — continue with the word "continue" (`tools/resume/resume.py`); the first line of the first reply — where it stopped, what awaits a decision, what was interrupted (task journal, `tools/journal/journal.py`); in the project's first session the first reply line offers the `/jdi-intro` tour — once per project (mark `.jdi/intro-shown`; delete it — offered again; `install.sh --remove` does not touch it).

There too — **stops before action** (`modules/claude-code/hooks.py`, hook `PreToolUse`; Bash, file edit, terminal, SQL and IDE patch): `git commit`, `git push`, `git merge`/`rebase`/`cherry-pick`/`pull`, git commands that lose work (`reset --hard`, `clean -f`, `stash`, `branch -D`), DB schema and bulk edits, stack migrations, volume removal, writing to an MR (reply, review findings, approve, merge), reading secret files by command (`.env`, keys, `auth.json`), sending data outward (`curl` with a body, `scp`) — Claude Code's "yes" prompt every time; Claude authorship lines in a commit, editing dependency code (`vendor/`, Go module cache), resolving a thread, editing the framework copy in the project, writing to the project by the reviewer and security engineer (`jdi-review`, `jdi-security`: only a report in `.jdi/tasks/`), editing code or task artifacts by an interpreter script in a command (developer, QA, designers), a role killing processes by name or group (`pkill`, `killall`, `kill 0`) — denied with a reason. Reading the same secret files with built-in tools is closed by `permissions.deny` in the same file. Stops are data: `core/guard.json` and the `guard` slot of the project's modules (`core/contract.md`, «Stops before action»). After context compaction mid framework command the same script reminds the session to restart, and the `PreToolUse` hook allows until then only reading, the task records and the restart scripts (opencode — the reminder only); and the `SubagentStop` hook does not let a `jdi-*` agent finish with an empty answer, nor the developer (`jdi-code`) while the check gates on its files are red (`approaches/process/self-check.md`, «Running checks»). opencode runtime — the same through its plugin (`modules/opencode/ops.md`); no `.claude/` hooks or role copies, no Claude permissions hint. Adding `permissions.ask` to `~/.claude/settings.json` by hand is no longer needed. **Autonomy** — `.jdi/settings.json` `"autonomy": {"permissions": "full", "ask": ["network-upload", "db-volume"], "questions": "recommended"}`, each part optional and off by default: `permissions: full` — no permission prompts (stops with `ask` and the runtime's own, Claude Code — the hook answers «allow»; opencode — its `ask` patterns only for the listed stops), denials stay; `questions: recommended` — project questions decided by their recommendation and listed in the result; commit, push and DB actions on non-test data are still asked (`approaches/process/role-chain.md#autonomy`). After a change — `install.sh --update <project>` for opencode.

**Setup wizard** (`tools/install/wizard.py`): `./install.sh <project>` in a terminal asks — language of talk and task artifacts (`.jdi/settings.json`), environment (Claude Code, opencode or both), directions (one list from `modules/*/module.json`, preselected by project files), stack per code direction (detect), hosting / IDE / organization (IDE and UI tests are preselected only with a code direction), models (cloud; local — server address, model from the server, card with its window; hybrid — roles on the local model), shared task statistics — folder? (empty — off; `--stats-dir`), then a summary to confirm, then requirements (above). Arrows and space; numbered input when not a terminal. Repeated run — shows the current setup, you pick what to change. `--yes` or values (`--lang`, `--runtime a,b|both`, `--directions a,b`, `--stack x,y`, `--model N --model-url U`; hybrid — plus `--hybrid --local-roles a,b --cloud-model NAME`; `--stats-dir DIR`) — no questions: flags, else current, else detect (`--stack go` keeps a listed `gosdk-github`: a flag replaces only what it names); `--update` asks nothing and keeps the answers. `.jdi/modules.json` is committed (team agreement; roles take modules only from it); a model address — only `.jdi/models.local.json` or `JDI_MODEL_<NAME>_URL`. Modules are copied by the list: changed it — `install.sh --update <project>`; roles no longer listed are removed.

**Local and hybrid models.** Local — one server model for everything (`--model N --model-url U`); a session model with a window under 64K tokens works in compact mode: `/jdi` reads a short orchestrator pack and takes only short-path tasks, a larger task stops with options (split, a bigger-window or hybrid model, by hand) — `approaches/process/models.md`, «Compact orchestrator». Hybrid — chosen roles on the local model, the orchestrator and the rest in the cloud: opencode gets two providers (the cloud key — only `{env:ANTHROPIC_API_KEY}`), Claude Code needs a gateway for the local roles (LiteLLM, claude-code-router; not installed automatically — `approaches/process/models.md`, «How a role gets to a model»). Before work: `python3 .jdi/framework/tools/models/models.py check --project <project>` — config, the full request against each window, gateway need; `--probe` — one tiny request per server model (empty or cut-off answer — a finding). opencode step by step — `modules/opencode/SETUP.md` (in the project copy when opencode is in the module list). What to expect: a 14B model on one 12 GB card (24K window, ~4 tok/s) — small fixes only, and it often fails them; for real tasks — hybrid (orchestrator and review in the cloud) or a bigger and faster model (`SETUP.md`, "What to expect").

The framework's working files in the project are in `.jdi/` (`.claude/` — only what the Claude Code runtime itself needs): module list `modules.json`, model config `models.json` and cards `models/` (committed); project rules and everything else the framework knows about the project — `AGENTS.md` in the project root (`approaches/process/project-doc.md`); model addresses `models.local.json`, statistics folder `settings.local.json`, marks `resume.json`, `intro-shown`, metrics log `metrics.jsonl`, map `map/`, temporary files `tmp/`, logs `logs/` (in `.jdi/.gitignore`); the `framework` copy. **Moving from the old names** (`/dev*`, agents `df-*`, files `.claude/df-*`): `install.sh <project>` moves `.claude/df-*`, `.claude/dev-rules.md`, `.claude/models/` into `.jdi/` (if the new ones do not exist yet; card paths in `models.json` follow), removes the symlinks `.claude/skills/dev*`, `.claude/agents/df-*.md` and the old hooks and installs new ones; moved files tracked in the project's git — commit them. Until moved, tools read the old path and print «old path … — move it: install.sh <project>»; model address variables — `JDI_MODEL_<NAME>_URL`/`_KEY` (the old `DF_MODEL_*` are read with a hint).

**Task and program folders**: task artifacts — `.jdi/tasks/<key>/` (setting `task_artifacts`: `local` — hidden by the line `/tasks/` of `.jdi/.gitignore`, `committed` — tracked), `/jdi-parallel` programs — `.jdi/parallel/<name>/` in the main copy. A project with the old layout `docs/tasks/`, `docs/parallel/`: `install.sh <project>` and `--update` move the folders with JDI files by `git mv` (`tools/install/move_tasks.py`, nested repositories too; nothing is committed — commit the rename yourself). Lines: `moved   N task(s): docs/tasks -> .jdi/tasks` (`(in work: <key> — restart the session)` — restart it), `moved   N program(s): docs/parallel -> .jdi/parallel` (`restart the coordinator`), suffix `; docs/ is empty` — remove the folder if you like; a key in both places — file by file, a differing file is never overwritten: `conflict <key>: N file(s) differ` — compare by hand; a folder without JDI files — `skipped`. A second run changes nothing. Until moved, the session start and `journal.py status` print `old layout: N task(s) in docs/tasks — move them: install.sh --update <project>`. **After the move update the framework copy of every participant** before committing task artifacts: an old copy does not see `.jdi/tasks`, creates new tasks in `docs/tasks` again and, with `committed`, does not scan `.jdi/tasks` for leaks in a commit. Rollback: the previous copy does not move back — by hand `git mv .jdi/tasks docs/tasks` (programs — `git mv .jdi/parallel docs/parallel`).

Skills and agents — only into the project: in `~/.claude` their descriptions would load into every session of every project. A path occupied by someone else's file or link is skipped by the script with `skip` — sort it out by hand. Repeated runs are safe.

In a PHP project `install.sh` also picks the PHP container (below).

Moving from the old installation (skills and agents in `~/.claude`): `rm ~/.claude/skills/dev ~/.claude/skills/dev-* ~/.claude/agents/df-*.md` and remove the `/dev*` lines from `~/.claude/CLAUDE.md`, otherwise skills are duplicated.

## 2. PHP container

Shared services of runs (PHP, PostgreSQL, Node tools) live in one compose project `jdi/` inside your Docker folder; the framework creates nothing else there and never touches your own compose projects, containers, images and volumes. The folder is asked once in the terminal and remembered in the machine registry; not in a terminal — the line `docker folder not chosen — python3 {DF}/modules/software/run_env.py docker-dir <folder>` (exit 2). A service idle for 24 hours (`machine.service_idle_h`) is stopped; caches live in volumes `jdi_*`.

For a project the PHP container is taken in order: `--container`, `PHP_CONTAINER`, the registry row of the project, the only container with the project mounted, the `jdi/` php service. For a PHP reference example (`php-check/run.sh` of modules `laravel` and SDK modules) — explicit, `PHP_CONTAINER`, then the `jdi/` php service; a foreign container is not picked. The choice is remembered in the machine registry (`machine.json`, local, not in git); to change — `PHP_CONTAINER` or `tools/data/jdi_machine.py show`. The old `.php-containers.json` is read once into the registry. Details — `tools/lint/README.md`.

**Project not mounted in the container** (e.g. outside the folder the container sees): gates run on a copy — `modules/laravel/php-check/run.sh [--stand <dir>] --project <dir>` copies the project into the container with the stand's vendor (stack slot `verify.stand`; `selfcheck.py --container` does it itself and warns "checked on a copy with the stand's vendor"). Exit 3 — the stand's vendor does not fit the project's `composer.json` ("gates not run" with the missing packages/versions). Variables: `DF_CONTAINER` (read after `PHP_CONTAINER`), `DF_STAND_DIRS` (extra stand folders).

## 3. Restart the runtime and check

- `/jdi` and `/jdi-*` are in the command list (no triggers needed in `~/.claude/CLAUDE.md`); in the project's first session the first reply line offers the `/jdi-intro` tour;
- agents are listed (Claude Code `/agents`, opencode `.opencode/agents/`): `jdi-analyst`, `jdi-architect`, `jdi-security`, `jdi-qa`, `jdi-code`, `jdi-review`, `jdi-factcheck` and the directions' own roles; `jdi-critic` — only with a direction whose chain has a critic (analysis, research, documents…), `/jdi-mr` — only with hosting that has MR threads (`gitlab`); `install.sh --update` removes them when the modules no longer ask;
- `<project>/.jdi/framework/VERSION` — clone commit and project modules.

## 4. Project setup (optional)

- **Project rules** — section «Project rules» of `AGENTS.md` (the project doc for any AI, `approaches/process/project-doc.md`; an old `.jdi/rules.md` is moved there by `install.sh --update` — `tools/project/doc.py migrate` — and removed; commit both): service specifics that override the framework (except what is not overridable — `core/contract.md`, «Rule override»). Filled at the deviation log review or by `/jdi-config rule "<text>"` (checked against the framework: duplicate, contradiction, not overridable — explained).
- **Own modules** — `/jdi-config module new org|stack|direction <name> [--path <folder>]`: a module from the framework template in `.jdi/modules/<name>` (or your folder inside the project), connected in `.jdi/modules.json` by its `source`; it prints what is left to fill (`tools/modules/ready.py`). Its roles reach `.claude/` after `install.sh --update <project>`.
- **Rule overrides** — `/jdi-config override <file#anchor>`: only a rule marked «overridable by a module», written into the project's own module and checked (`tools/modules/check.py --project <project>`); `/jdi-config show` — modules, project rules, overrides, models.
- **SDK/core reference for the project's version** — roles offer to rebuild it themselves if the project's versions differ from those `reference/` was built from ([TOOLS.md](TOOLS.md), «SDK references»).

## 5. IDE for code navigation (optional)

With the project open in an IDE, agents look up declarations and signatures via its index, otherwise grep (`approaches/process/code-navigation.md`; IntelliJ IDEA — module `modules/idea/`, connected by default with a code direction).

In the IDE: **Settings → Tools → MCP Server → Enable MCP Server**, then connect the server under the name `idea` — per runtime (Claude Code — `claude mcp add` and four allowed tools, opencode — `install.sh` writes it into `.opencode/opencode.json`): `modules/idea/README.md`, «Setup». Each agent's result has `navigation: IDE` or `navigation: grep (<reason>)`.

## Update

JDI keeps a local registry of installed projects in `projects.json`. Its directory is
`~/Library/Application Support/JDI` on macOS, `${XDG_STATE_HOME:-~/.local/state}/jdi`
on Linux and WSL, and `%LOCALAPPDATA%\JDI` for native Windows Python. Set `JDI_HOME`
to use another directory. The same directory holds `machine.json` — the machine registry (Docker folder, infrastructure notes, services, tools, what runs created) shared by all projects; on the first `--update` the old `~/.config/jdi` files (`machine.json`, `infra.md`, `sources.json`) are moved into it, one line `machine registry: …`; `JDI_CONFIG_DIR` is only the source of that move for one release. Install, update and removal refresh
the registry automatically. The browser installer uses the same registry.

```sh
./install.sh --projects list
./install.sh --projects register /path/to/installed/project /path/to/another/project
```

JDI uses the same directory for `framework/changes.jsonl` (install, update and removal
outcomes) and `framework/feedback.jsonl` (framework-scoped deviation references and
operational failures). Task completion links relevant `rules-log.md` rows by project,
task and row. Apart from those references the journals store structured metadata.
Read the journal paths and recent events from any JDI source checkout:

```sh
./install.sh --logs paths
./install.sh --logs report
./install.sh --logs report changes
```

On Windows, run the installer and runtime hooks in WSL. To read or manage state with
native Windows Python, use `py -3 tools/install/registry.py list` and
`py -3 tools/data/jdi_logs.py report` (or `paths`). The Windows and WSL defaults
are separate.

```bash
cd ~/AIProjects/jdi-framework && git pull && ./install.sh --update <project folder>
```
The copy changes only this way; edited in place — stop (`--force` overwrites the edits). Module packs of the project come from the source saved in `.jdi/settings.json` (`packs`): a git URL — its current version, a folder — as it is now. After updating — restart the runtime (Claude Code, opencode). Old files of earlier versions in the project (`checks-*.log`, `pack-*-context.md` in task folders, `.jdi/logs/`) are listed after the copy: in a terminal — removal only on your «yes»; otherwise one line with `tools/install/legacy.py clean <project> --yes`; files in git stay. Setting `machine.lint_cache_gb` (5) limits the lint cache `~/.cache/jdi-lint`.

## Removal

```bash
./install.sh --remove <project folder>
```
Removed: the copy and JDI roles (per the `VERSION` list; other files in `.claude/` stay), symlinks (and the old `/dev*`, `df-*`), the resume hook, stops, the project map and the system context git hooks; the module list and model config in `.jdi/`, `AGENTS.md` and its bridge `CLAUDE.md` stay. IDE: Claude Code — `claude mcp remove idea --scope user` and the `mcp__idea__*` lines from `permissions.allow` in `~/.claude/settings.json`; opencode — `mcp.idea` is removed with the install.

### Session overview

Claude Code and Codex receive a short overview from the installed session-start hook. It lists the selected module chains and their declared capabilities. Use `python3 .jdi/framework/tools/modules/overview.py .` to inspect the overview. The hook also runs a `git fetch` (up to 3 s): a repository behind `origin` or not checked adds a stop line (`approaches/process/git.md#start-check`). Update an existing installation to enable it. Codex requires project trust and hook approval.
