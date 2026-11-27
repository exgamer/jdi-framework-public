# lint — framework mechanical rules on a project, no files in the project

Checks project code with the framework rules handed to analyzers (tables — `lint/RULES.md` of stack modules, format — `tools/lint/RULES.md`). **Nothing is created or changed in the project**: the config is built for the project and written outside it; the project's own configs (`.golangci.yml`, `phpstan.neon`) are neither read nor touched — a separate run.

`lint.py` is the core dispatcher: it takes the stack engine and module profiles from the `lint.engine` slot of manifests (`core/modules.md`, «Slots»). The stack name (`go`, `php`) is the engine's slot key; along the module chain (`requires`) the first module with the slot gives the engine (`run`, `finished`, for Go also `render`), the next ones give profiles the engine takes by name. **The profile — by the project's modules**, no flag (`tools/modules/manifest.py`, `lint_profile`): the nearest `.jdi/modules.json` up to the git root, else detection in the folder; a module example folder — its owner module's chain; the most specific module of the stack with the slot wins (PHP: `laravel`, a package-set profile over it; Go: an SDK module `gosdk-*`), none — the engine only; two profiles not on one chain (two SDK modules of one stack) — exit 2 with the reason. Next to the slot file — the module's `RULES.md`; the remainder is printed from the tables of the whole chain. The core names no modules — a new stack or SDK plugs in with its own module. `--layers` — the engine's optional `layers(a, project)` hook: its layer and domain rules alone on the whole project (the same config the full run builds), static and read-only, also on a folder of `untrusted_code`; the last line `layers: ran (<tool>); findings: N` or `layers: not run — <reason>` (`LAYERS_LINE`, read by a system audit — slot `layers.check`, `core/modules.md`); an engine without the hook — «not run»; the first `LAYERS_SHOWN` finding lines and «… N more», `--all` — every one.

## Go

```bash
python3 tools/lint/lint.py go <project>              # all code (legacy too)
python3 tools/lint/lint.py go <project> --base <rev> # only new relative to the revision — the task diff
python3 tools/lint/lint.py go <project> --render     # print the built config
python3 tools/lint/lint.py go <project> --layers     # only the layer rules (slot layers.check; static, read-only)
```

- Rule set — per module: without a profile — rules of the language module `go` and the core layers (its `lint/RULES.md`); a project on an SDK (an SDK module `gosdk-*` in its modules) — plus rules of the SDK module (its `lint/RULES.md`: errcheck exclusions and SDK build paths, SDK gocheck rules).

- Needs `golangci-lint` v2 on the machine, installed once (`brew install golangci-lint`), not into the project.
- Config — `~/.cache/jdi-lint/<project>/golangci.yml`: module from `go.mod`, domains from `internal/domains/*` (one rule "a domain does not import another" per domain; `common` and `shared` — a shared module, not a domain).
- Then — the framework analyzer gocheck (`lint/gocheck/` of module `go`; Go, standard library only, AST parsing; SDK module rules — the source of its profile, built together with gocheck into one binary): rules golangci-lint lacks — references to task artifacts in comments and strings (`R15:`, `design §`, `docs/tasks/`), a pointer to an entity field returned from its method (`state-pointer-returned`) an external package error without `%w` wrapping in `internal/infrastructure/**` (`error-not-wrapped`) and files `types.go`/`const.go`/`constants.go`/`consts.go`/`utils.go`/`helpers.go`/`common.go`/`misc.go` always; with an SDK profile (`gocheck -sdk <profile>`) also paginator `SetTimeout` with `time.Second`, tag `validate` without `binding` or with other rules in `internal/entrypoints/`, files `ports.go`/`interfaces.go`/`dependencies.go`, DI container outside cores, `app.go` and `module.go` bootstrap (`di-resolve-in-business-code`). Built in `~/.cache/jdi-lint/` once per source version (needs `go`, no network); with `--base` — only changed and new `.go`.
- Then — line rules (section «Line rules»).
- Project tests do not compile — the run says so and analyzes without tests.
- Project code does not compile (golangci reports only `typecheck`, other rules silently off) — line «project code does not compile: <pkgs> — project problem» and a rerun without these packages and packages importing them (by `go list`, tests too); the remainder prints their list — check task code in them by eye in full.

## PHP

```bash
python3 tools/lint/lint.py php <project> --sub <subproject> [--container <name>] [--base <rev>]
```

- Three levels, each its own module: `php` — engine and shared PHP (`lint/` of module `php`: `engine.py`, `php_rules.py`, phpstan in a container, container choice; layers and domains, transaction side effects, repository parameters, workflow boundaries, empty catch, debug output, structure metrics, line rules of the language) — every PHP project, plain PHP gets only these; `laravel` — framework profile (`lint/profile.py` of module `laravel`: facades, `env()`, `app()`, Eloquent relations, state writes, raw SQL, Request bounds, routes `php_routes.py`; Eloquent model — only in Infrastructure); a package set over Laravel — its module's profile over `laravel` (`lint/profile.py`: its own exceptions to the layer rules, core API, names, routes). Reference examples — `examples/` of each profile's module (that module's profile).

- Runs in the project's PHP container: needs the project's `vendor/autoload.php`. Container — `--container`, `PHP_CONTAINER`, remembered for the project, or the only running one with the project mounted; otherwise asks in the terminal and remembers (`lint/php_container.py` of module `php`, remembered in `.php-containers.json` next to it, developer-local, not in git; `install.sh` asks too). Project path inside the container — from its mounts.
- Parallelism of golangci (`--concurrency`) and phpstan (processes) — `DF_CPUS`, default a quarter of the cores.
- Framework tools — phpstan, `phpat/phpat`, `spaze/phpstan-disallowed-calls`, `phpstan/phpstan-deprecation-rules` (extension of a profile that needs it; no Laravel dependencies) — installed once into the container at `/tmp/df-lint`, not into the project; public packages, no token needed.
- Rules — for the subproject namespace (`psr-4` from `composer.json`) and its domains (`<sub>/Domains/*`; `Domains/Common` and `Domains/Shared` — a shared module, not a domain; domain modules — `Modules/*` and `src/Modules/*` with psr-4 `Domains/{Domain}/src` → `…\Domains\{Domain}`; a domain without `Modules/` — its directories except `Common`); rule classes (`LayersArchitecture` — phpat; own phpstan rules: shared — `TransactionSideEffectRule`, `RepositoryParamUnusedRule`, `WorkflowCallsWorkflowRule`, `EmptyCatchRule`; profile `laravel` — `StatusSetDirectlyRule` — writing `status`/`is_default` bypassing a transition, `EloquentRelationRule` — relations in a model, `RawSqlRule` — non-literal SQL in `…Raw()`, `RequestRulesRule`, `CatchLogOnlyRule` — a catch that only logs; a package-set profile — its own, e.g. `GenericExceptionRule`: `new \Exception`/`new \RuntimeException`, naming rules) — in the tools autoload (`/tmp/df-lint/rules/`).
- Routes (`<sub>/Entrypoints/**/routes.php`: `X::class` when aliased in `bootstrap/app.php`; id in a path without a constraint; a route without `auth` next to routes of its file with it; a login/OTP/reset/promo-like route without `throttle` (under authentication — a candidate); with a profile that sets `ROUTES` — plus response middleware first — `api.response`, alias `ApiResponseMiddleware` or a group from the project's `bootstrap/app.php`, and `403` in Swagger for a route under `permission:`) — `lint/php_routes.py` of module `laravel` (profile `laravel` and over it) on the host after phpstan, no PHP; with `--base` — only findings touched by added diff lines (`git diff -U0`; a new file — whole): the id constraint line, the group or route chain, controller method attributes; old lines of a changed `routes.php` are not a task finding.
- Then — line rules on the subproject (section «Line rules»).
- **Only framework rules** are on (`customRulesetUsed`) — phpstan level checks and the project's own phpstan errors are not mixed in; the project's `@phpstan-ignore` for its level is not counted as "unmatched" (`reportUnmatchedIgnoredErrors: false`). Output — lines `file:line: message 🪪 identifier`; `use` of a forbidden class with its call in the same file — one finding (`disallowed.class`).
- `--base` — only changed PHP files of the subproject are analyzed.

## Playwright (UI tests)

`python3 tools/lint/lint.py playwright <UI tests root> [--base <rev>]` — engine `lint/engine.py` of module `playwright` (slot `test.ui`): Python tests — AST, TS/JS tests (`@playwright/test`) — line rules; standard library only, nothing to install; rules — its `lint/RULES.md`.

## Vue (Vue and Nuxt apps)

`python3 tools/lint/lint.py vue <project> [--base <rev>]` — engine `lint/engine.py` of module `vue`, profile `nuxt` for a Nuxt project: host checks (standard library), the chain's line rules (frontend), then eslint-plugin-vue rules through the project's own `node_modules/.bin/eslint` — the framework's options by `--rule` over the project config, only these rules counted. No installed eslint or a config that does not load — «eslint: not run», those rows go to the agent. Rules — `lint/RULES.md` of modules `vue` and `nuxt`.

## Line rules

`tools/lint/greps.py` (grep on the host, no analyzer), after the stack analyzers: rows — `lint/greps.json` of every module in the run chain (format — the script docstring); a finding fails the run, a «candidate — verify» line (`candidate: true`: enum copies, format copies, array index…) does not — the reviewer decides it by the rule in slot `review.checks`. With `--base` — changed and new files; summary `greps: files: N; findings: M; candidates: K`. Proof — `lint-proof/greps.py`.

## Suppressing checks in the diff

With `--base`, after the stack rules `lint.py` runs `tools/lint/diff_silence.py` (rule — `core/principles.md`, «Honest result», tag `check-silenced`): in **added lines** of the diff and in new task files — a suppression marker (skipped check, test, coverage) without a reason comment on the same or previous line, a new entry in an analyzer config block that disables a check, or a config weakened relative to the revision. Core — the mechanism (diff, reason, indentation-based config parsing); markers, files and config blocks — the language **suppression profile**: attribute `SILENCE` of the `lint.engine` slot file (engine or SDK module profile of the chain), fields — in the `diff_silence.py` docstring, what the profile catches — row `check-silenced` in the module's `RULES.md`. Finding — `file:line: [check-silenced] …`, summary — line `silence: files: N; findings: M`. With `--sub` (monorepo) — only subproject files and the profile's `SUB_ROOT` configs in the project and subproject root. Does not run without `--base`: old project suppressions are not task findings. Standalone, without analyzers: `python3 tools/lint/diff_silence.py <project> --base <rev> [--sub <subproject>] [--stack <stack>]` (without `--stack` — profiles of all stacks). Proof — in framework maintenance (`lint-proof/silence.py`: reference examples whole as a diff — 0).

## Limitations

- The analyzer covers checklist items partially: what it catches exactly and what remains for the agent — columns «Catches exactly» and «Remainder — agent» in the `lint/RULES.md` tables of modules (e.g. "domain without DB" — import of `gorm` is caught, `database/sql` is not). A run that reached the end prints the list «Remaining — check by eye» for the rules of the run's module chain (from these tables — the reviewer need not open them); a run that did not reach the end — "no remainder". A reviewer checks only the remainder for listed rules; a developer goes through the whole checklist.
- `--base`: moving a file between layers (`git mv`) without new lines is not caught — check by eye; in a shared tree of parallel agents the diff includes others' edits — tell your findings by task files; PHP checks changed files whole — old violations in them are "inherited".
- `--no-install` (php) — do not install tools (review agent without network): missing — "did not run", exit 2. No PHP container — a hint, exit 2.

## Same rules as in the reference examples

Reference example configs are output of the same generators (`lint.py go … --render`, `php_rules.py` of module `php` with the example's profile); maintenance check `lint-rules.py` verifies example and template match, so the proof on the example (`lint-proof/go.py`, `php.py`: each rule catches a known violation) also covers the run on a project.

Checked on live Go and PHP projects: project `git status` identical before and after the run; findings — real layer violations in existing code (workflow calls workflow, port type from infrastructure, domain depends on another domain).
