# System audit tools

The scripts of `/jdi-audit` (`modules/audit/system-audit.md`). A workspace — a folder outside the system's
repositories with the framework installed; the manifest `system.yaml` in it lists the repositories:

```yaml
system: shop
ref: main
repos:
  - git@git.example.com:shop/api.git
  - ../web
```

The task list of a run (`tasks.json`) goes into a project's backlog by `backlog_source.py` (slot `backlog.source`): `python3 .jdi/framework/tools/backlog/backlog.py import <project> <run>/tasks.json` — a `debt` row per task with its level; the reader is found through the project's modules, so that project connects `audit` (else exit 1 «no reader»).

Everything else is detected and shown to confirm (`manifest.py show`, `confirm`): stack, role, trust zone, `front` (what stands in
front: `ingress`, `gateway`, `waf`, `mesh`, `network-policy`, `rate-limit`, `tls` or `none`; asked, `confirm --all` skips it), links between
repositories, tracker. Optional `recipients` — who receives the report. A repository on another branch — a mapping with `repo` and `ref`:

```yaml
  - repo: git@git.example.com:shop/mobile.git
    ref: release
```

Optional `decisions` — the project's architecture decisions (ADR), read-only: of a repository — paths in it, system-wide — a
local folder (`system-audit.md#decisions`). `pin` copies a local folder's documents into the run and parses the records
(`decisions.py`):

```yaml
decisions: [../Документация/Техника/adr]
repos:
  - repo: git@git.example.com:shop/api.git
    decisions: [docs/adr]
```

- `manifest.py init <ws>` — the wizard; `add-repo`, `edit`, `confirm` — edits; `check` — validation.
- `audit.py pin|scan|map|merge|delta|status <ws>` — the phases done by script; the run — `<ws>/{TASKS}/system-audit-<date>/`.
  `pin` puts the clones without the user's «yes» into `untrusted_code` of `<ws>/.jdi/settings.json` (`tools/guard/untrusted.py`):
  `lint.py`, `selfcheck.py` do not run them on this machine; the module's stop `audit-repo-run` (`guard.json`) keeps
  every agent but Phase 8 `jdi-qa` and the design agent from running the repositories' code.
  `pin --key <run>` again: the phase marks stay while every commit stays; a moved commit drops the later ones. A local
  path in the manifest — only with `pin --allow-local`. `pin --ref <id>=<branch>` — another branch for this run only
  (`state.json`, the manifest unchanged). `pin` also prints, without changing the exit code: a module of a connected pack
  (`settings.json` `packs`) that fits a clone by its `detect` but is not in the copy — `install.sh --update --stack <module>`
  and pin again (a pack folder's `module.json` is read, a git URL is never fetched; the source is not printed); and two
  repositories of different addresses pinned to one commit — `--ref <id>=<branch>` or `manifest.py edit … ref=`. An address
  with credentials never reaches `state.json` or git's error lines. `status` warns when the framework copy is behind its clone.
  `merge` asks about an agent's level two steps off its tag's catalog row (`--level <id>=catalog|<tag>`: the catalog's level, or another tag whose row holds the agent's level); `delta` counts
  apart a moved file or line, a level changed by the method and a finding gone with the scope.
  `pin --lang ru|en` — the run's language (default ru): the agents' briefs, diagrams, task titles, the report.
  `pin --only <dims>` — the dimensions of `/jdi-audit --only` (`brief.md` lists each component's; `design` — web and
  mobile). `map` also writes `map/pd.json` (personal data candidates, `tools/map/pd.py`) and, against the previous run,
  `old-client-broken` rows for the routes client components called and lost (`tools/map/system.py delta`).
- `audit.py allow <ws> ID…` — the user's «yes» to run these repositories here (Phase 1a/4): their clones leave
  `untrusted_code` (`coverage --run` does the same); the «yes» is kept in `state.json` over a repin.
- `audit.py tasks <ws>` — a task draft from the open findings: `tasks.md` by stack with quick fixes, `tasks.csv` for the
  Jira CSV import (Summary, Description, Priority, Labels — the tag, Labels — the axis, Component), `tasks.json` — effort
  S/M/L by the rule (places and files), the coordinator's changes — `tasks --set T<n> effort=…|title=…|join=…|needs=…`,
  kept on a rerun; the urgent tasks with their reason; `ai/` — the same tasks as blocks for an agent in the component's
  repository (`/jdi-fix` — [SECURITY], [ERROR], `/jdi` — the rest; a task of no one repository — a list in
  the README of `ai/` to agree between the teams). Owner — `CODEOWNERS` of the clone (`CODEOWNERS`, `.github/`,
  `.gitlab/`, `docs/`; the last matching line wins, as on GitHub and GitLab), else the component.
  Zone — who fixes it: the team, DevOps (a deploy or CI file, a delivery tag), the platform or the product (bucket
  «outside»: no points, no letter cap, a block of the report); `needs` — the fix waits for the other side of a link.
- `audit.py decide <ws> (--task T… | --finding ID…) (--status … --until … | --owner devops|platform|product | --level
  LEVEL --proof TEXT) --reason … --by …` — a decision on tasks (the team's answer, `/jdi-audit respond`); `--level
  --proof` — a level moved on a proof in `qa.md`, this run only; `--finding` — by the finding's id, for an unverified
  finding that has no task: exceptions per finding into `<ws>/.jdi/suppressions.json`,
  applied to the run's `findings.jsonl` at once, kept for the next runs; then `tasks`, `report` (after `clean` —
  the components' role, stack and tests fact kept in `state.json`, the owner — from the last `tasks.json`).
- `audit.py context <ws> [--light]` — the system context `system/` for `/jdi` tasks in the components' projects
  (`approaches/process/systems.md#context`); a finished `report` writes it too; `--light` — a run «context only»
  (`/jdi-audit --context`): the findings of the last full run kept.
- `audit.py report <ws> [--html-only] [--lang ru|en] [--draft]` — `report/report.pdf` of the run by `modules/pdf`,
  «confidential», by slot `audit.assessment`. The coordinator's `summary.json` is required (schema —
  `modules/audit/skills/jdi-audit/SKILL.md`, Phase 10): a field missing — exit 1 naming it; `--draft` — a report stamped «Черновик».
  The main part: the system's tiles (each with what it counts), about the system, the verdict, the components, the summary by direction (the result counted from the
  findings and facts), strengths, system risks, between services (`cross/*.md` link verdicts and invariants), the plan
  by actions, scope and limits, open questions, the tile of the findings by bucket; the findings in three blocks by
  bucket (`triage`, the guide's `#triage`, the coordinator's moves — `summary.json` `triage`): «Срочно», «В бэклог»,
  «Необязательно», each with the same direction sections (one problem in several places — one row; secrets — one table
  by repository; tags by their names of `tag-names.json` plus each module's own `modules/<m>/tag-names.json`; an empty
  section — «нет»); the appendices — the conclusions by direction, UX/UI, tests, personal data, architecture (C4, every
  link), the tasks «Срочно» and «В бэклог», evidence and the run. It prints the cells over the limits, the mostly Latin
  ones and the findings by bucket. `tasks` — the bucket of each task in `tasks.json`, `tasks.md`, `tasks.csv`.
- `audit.py tools <ws> [--declined NAME,…]` (also printed by `pin`) — the programs `scan` runs for these clones: each
  clone's slot `deps.audit` and `deps.outdated` program (composer, govulncheck, npm…), the modules' scanners whose
  files the clone has (slot `scanners`: hadolint, checkov, gosec, go-mod-tidy, jscpd, trivy, semgrep, composer-unused, knip, Larastan —
  Docker); state, the install command for this OS (the `tools` entries of the module manifests and `core/tools.json`),
  the downloads they need (a scanner's `downloads`), a scanner that runs the repository's code (`runs_code`) → `scan/tools.json`. The
  first question of `/jdi-audit` after `pin`; `--declined` — the ones the user chose not to install: `scan` writes their
  «not run» as «not installed — the user's refusal» (the report — «отказ пользователя»).
- `audit.py scan <ws> [--scanners-network] [--run ID …]` — `leaks.py --history --rev <pinned commit>` (one row per secret and
  place; in test paths — [INFO], counted apart), `deps/audit.py` (a vulnerable package — dev or shipped and the chain by
  the lock file, `deps/origin.py`; a dev-only one — «optional»), `deps/outdated.py --json` (one folded row per package
  manager), `deps/eol.py --json` (end of support, slot `deps.eol` of the modules), `scan/scan.py --json` (the modules'
  scanners, slot `scanners`: hadolint, checkov, gosec, go-mod-tidy, composer-unused (Docker, with the flag), jscpd, trivy and semgrep — their downloads, the
  vulnerability database and the rules, only with `--scanners-network` → `scan.py --network`, without it trivy offline
  on a cached database, semgrep not run; trivy's vulnerable packages — dev or shipped by the lock file as above; Larastan and knip —
  only for a repository of `--run`, the user's «yes» to run its code here, and with `--scanners-network`), `deps/licenses.py --json` (copyleft licenses, slot
  `deps.licenses`), `scan.py --cross` once over all clones (code duplicated between repositories →
  `scan/cross-hints.jsonl` for the Phase 7 agents), `hotspots.py` (hot spots and one-owner modules of the git history before
  the pinned commit); a scanner's result with no catalog tag in its `scanners.json` — `scan/hints.jsonl` for the Phase 6
  agents.
- `audit.py coverage <ws> [--run ID …] [--docker ID …] [--host-keys ID …] [--elsewhere ID=ENV …] [--timeout S]` — slot
  `test.coverage` on this machine in the repositories allowed to run code here (none in the modules — slot
  `test.coverage.docker`); `--docker` — allowed only in a container: slot `test.coverage.docker` (tests in Docker,
  without network); `--host-keys` — dependencies by this machine's tools → `coverage.json`; `--elsewhere` — allowed only
  in another environment, not measured; `--timeout` — seconds per command (900), over it — «not run» with the reason.
  Failed tests with a report — the percent with a note in the report.
- Own modules of a repository (rows of its `.jdi/modules.json` with a `source` not `{DF}/…`) — untrusted input, read only by
  the user's permission per repository: `audit.py pin <ws> --own-modules ID/NAME,ID/NAME` (a bare NAME — refused, exit 2:
  one «yes» never covers a module name in every repository) puts their text slots (`checklist`, `review.checks`,
  `review.tags`, `structure`, `style`, `security`; clean of control, bidi and invisible characters, up to 200 lines a file)
  into `brief.md` between marked lines, «rules of the repository» — they add checks, the framework's rules win; the
  permission holds the clone's commit and the sha256 of `module.json`. A path outside the clone after `realpath` and every
  executable slot — «not read». Without the permission the clone's own list is not read at all, a list at an old place
  (`.claude/df-modules.json`) — never: the slot table is the detection plus the role's direction, and `scan`, `coverage`
  use the framework's modules only.
  `audit.py own-checks <ws> [--run ID …] [--timeout S]` — the last step of Phase 8: their `verify.commands` run in the
  clone only for an allowed module and a repository of `--run`, in an environment without tokens and keys, the process
  group killed over the timeout, the output's end masked → `scan/own-checks.json`; otherwise «not run: reason», exit 0.
  A project without an own module — one row «no own module», the audit ends.
- C4 — `c1`, `c2`, `c3-<id>`, `deployment-<id>` by `map`, `dynamic-<scenario>` by `merge` (`tools/c4/c4.py`).
- `audit.py clean <ws> [--keep [ID …]]` — deletes the clones `repos/<id>` after the run; nothing outside `repos/`.
- Scores — `score.py`; their numbers (penalties by level, the share of an unconfirmed [SECURITY], the exposure of a trust
  zone, role weights, letters, priorities, the triage lists, quick fixes) — only `score.json`.

Keys, defaults and the format — the docstring of `manifest.py`. A reference system with seeded defects to run the audit on —
[`examples/system/`](examples/system/README.md).
