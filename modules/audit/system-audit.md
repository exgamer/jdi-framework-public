# System audit: `/jdi-audit`

Run — `/jdi-audit`. An audit of a system of several repositories (backend, web, mobile, infrastructure, external
partners): what is wrong inside each component and on the links between them. One repository and security only —
`/jdi-security audit` (`approaches/process/security-audit.md`).

The audit only orchestrates: phases, manifest, questions, budget, the findings file. Every check lives in its own place —
the core, a direction, a stack — and this file links to it; a check written only here is a gap (`core/rules-evolution.md`).

## Workspace and manifest

- **Workspace** — a folder outside the system's repositories with the framework installed (`install.sh <workspace>`;
  installed before the wizard wrote `system.yaml` — `install.sh --update <workspace>` after it, `audit.py pin` stops until then):
  `system.yaml`, the audit's own clones `repos/<id>/` (ignored), a run — the task folder
  `{TASKS}/system-audit-<YYYY-MM-DD>[-N]/` (a second run of the day — the next `-N`). Nothing is written into the
  user's repositories; confirmation tests are written only in the clone.
- **Agents' project root** — the workspace (`{DF}` — its `.jdi/framework`); the target — the clone, its stack — the clone's
  slot table in `brief.md` of the run (`audit.py pin`: by detection plus the direction of its role and the
  workspace's organization module — a component without a stack module still gets its direction; nothing written
  into the clone). Each role keeps its
  own contract: it writes only the files its stops allow (a review — `<id>/review.md` of the run).
- **Manifest** `system.yaml` — the user gives only the repositories (a link or a path, a branch); the rest is detected and
  shown to confirm: stack — by detection only (the repository's own module list is untrusted input and is not read), role — the stack chain's direction, else the `signs` of the modules (`package.json` dependencies; two roles — shown «detected — confirm»), trust zone — by role, what stands in front (`front`: ingress,
  gateway, WAF, mesh, NetworkPolicy, rate limit, TLS) — by the deploy files, else a question (`approaches/process/security.md#front`), links —
  the system map, tracker — the workspace modules; the project's decisions (`decisions`) — asked with the repositories
  (`#decisions`). Format, keys and defaults — `modules/audit/manifest.py`, an example — `modules/audit/README.md`; a reference system with seeded defects — `modules/audit/examples/system/README.md`.
- First run — `manifest.py init` (a wizard of questions); an edit — one command (`add-repo`, `edit`, `confirm`); `check`
  before each run. `edit` and `add-repo` check the edited record: its errors — nothing is saved (exit 1); errors elsewhere — warnings, saved. A link with credentials (a password, or any user in `http(s)://`) is refused by `init` and `add-repo` and is a `check` error (SSH or a credential helper): the token never reaches a clone or a run folder.
- A local path is read as it is locally: for what runs in production — the link (`core/principles.md#checked-state`). The user's local copy of a linked repository — `local` of the repository (`manifest.py init --local-dir`, the wizard asks): `pin` clones from the server with `--reference` to it — fast, the state stays the server's.
  `audit.py pin` takes a local path only with `--allow-local`.

## Phases

| # | Phase | Who | Result in the run folder |
|---|---|---|---|
| 0 | Manifest | `manifest.py init`, `check` | `system.yaml` |
| 1 | Checked state | `audit.py pin` | clones at `ref`, `state.json` — the commit of each repository |
| 1a | Scanners' programs — the first question | `audit.py pin` (`tools`), coordinator | `scan/tools.json`: the missing programs with install commands; the user installs, declines (`tools --declined`), allows the downloads (also the layer checks' tools: import-linter, the PHP tools image; their programs — `tools` entries marked `slots: ["layers.check"]`) and, for a scanner that runs the code (Larastan), running each repository's code (`scan --run`) |
| 2 | Scanners | `audit.py scan` | `scan/findings.jsonl`, `scan/hints.jsonl`, `scan/cross-hints.jsonl`, `scan/not-run.txt`, `scan/layers.json` |
| 3 | System map and C4 | `audit.py map` | `map/system.json`, `map/findings.jsonl`, `map/pd.json`, `c4/` (C1, C2, C3 per repository, deployment) |
| 3a | Project decisions | `audit.py pin` (copy, parse; none listed — the phase skipped), coordinator | `decisions/decisions.json`, `decisions.md` |
| 4 | One list of questions | coordinator | `answers.md`, confirmed `system.yaml`, `map` again |
| 5 | System threat model | coordinator, from the map | `threats.md` |
| 6 | Components | agents | `<id>/security.md`, `<id>/review.md`, `<id>/design.md`, `design/<id>/` (screenshots) |
| 7 | Cross-service checks | agents | `cross/` — a report per group (personal data — group `pd`), `findings.jsonl`, `scenarios/*.json` |
| 8 | Confirmation | agents, `audit.py coverage` | `qa.md` — tests and runs, statuses in the findings; `coverage.json` |
| 9 | Findings and delta | `audit.py merge`, `delta` | `findings.jsonl`, `delta.json`, `c4/dynamic-*.md` |
| 10 | Result | `audit.py tasks` (`--set` — the coordinator's changes), coordinator (`summary.json`), `audit.py report`, coordinator, `audit.py clean` | `tasks.md`, `tasks.csv`, `report/report.pdf`, `result.md` |

A phase is marked in `state.json` — done or skipped with a reason (`audit.py mark`; the script phases mark themselves);
`audit.py status` reads only the marks (resuming after a restart).

## Rules

- **Checked state** — every finding points into the pinned commit of its repository (`<id>/<path>:<line>`, `state.json`);
  a result names the commits (`core/principles.md#checked-state`). A repository moved during the run — `pin --key <run>` again:
  a moved commit drops the marks of the later phases, they run again on the new commit.
- **Scanners before agents** — phase 2 before 5–7; agents get the scanners' findings and judge reach and false alarms,
  not search again (`approaches/process/security-audit.md`, A). A scanner «not run» — «Not checked» of the result. The modules declare
  what they scan, `audit.py scan` runs it: dependency freshness (slot `deps.outdated`, one folded finding per package
  manager), end of support of platforms (slot `deps.eol`), dependency licenses (slot `deps.licenses`, copyleft —
  `dependency-license-copyleft`), external scanners of the modules' files (slot `scanners`: hadolint, checkov of
  `devops`, gosec and unused Go dependencies (`go mod tidy -diff`, `dependency-unused`) of Go, jscpd — duplication
  candidates, also between repositories for phase 7, trivy and semgrep of `software`, unused dependencies of PHP (composer-unused) and JS/TS (knip — only where running
  the repository's code is allowed: it loads the project's configs), Larastan of Laravel — only where running the
  repository's code is allowed); <a id="hotspots"></a>hot spots of the git history — `modules/audit/hotspots.py` over 12
  months before the pinned commit: a file changed often and complex (churn × complexity, both in the top decile) —
  `code-hotspot`, the riskiest place to change, the first to cover with tests and split; a module with one author of
  ≥ 90 % of its commits — `single-owner-module`, knowledge in one head; abandoned code — a hint. A scanner's result maps
  to a catalog tag by its `scanners.json`, the rest — hints for phase 6; the downloads of trivy and semgrep (trivy's
  vulnerability database, semgrep's rules) and the dependency installs of composer-unused and knip — only on the
  phase 1a permission, without it trivy runs on a cached
  database or not at all, semgrep, composer-unused and knip — not at all.
- <a id="layers-check"></a>**Layers by program** — `audit.py scan` runs, per component, the slot `layers.check` of its
  modules: the same layer rules the stack's development run builds (`tools/lint/lint.py <stack> --layers`, a direction's
  own checker), static and read-only on the clone, so they run without the «yes» to run code; the stack is not named in
  the audit — a new stack plugs in by filling the slot (`core/modules.md`). Without the phase 1a download permission —
  `--no-install`: a tool not on the machine — not run. Findings — with their catalog tags (`layer-dependency-forbidden`,
  `domain-cross-domain-access`…), source `scanner:layers`; each result → `scan/layers.json`. The report names the
  component's layers level: «by program (<tool>)» with the findings, or «by eye» with the reason (layout not recognized,
  a tool missing or not downloaded, no slot for the stack); a check not run — also «Not checked».
- **Links — by the system map** — edges, authorization of edges, shared credentials and what to check by reading
  (`auth_check`, `unresolved`) come from `tools/map/system.py`; an agent checks what the map could not determine. A
  component without a stack module — mapped by its direction's part when the direction has slot `map.build` (a web
  client's calls — the frontend direction); an address variable not matched by name — `links` confirmed in phase 4.
- **C4 is mandatory** — C1 and C2 of the system and C3 of each mapped repository, generated (`tools/c4/c4.py`), with the
  checked commits; a repository without a map — «C3 not built — no stack map» in its architecture section. Deployment — from docker-compose, Kubernetes
  and Helm of any repository (none — «not drawn»); scenarios — from phase 7, a step without an edge of the map marked.
- <a id="decisions"></a>**Project decisions** — the ADR and architecture documents the manifest lists (`decisions`: of a
  repository — paths in it; system-wide — local folders). Read-only. `audit.py pin` reads a repository's paths in its
  clone and copies a system-wide folder's documents into `decisions/` of the run. Agents read only these copies and
  clones. No other path outside the workspace opens. The records are parsed by script (`modules/audit/decisions.py`:
  Nygard, MADR): id, title, status, date, the decision. A record not parsed — the coordinator reads it.
  - Phase 3a — the coordinator checks each accepted decision against the map, C4 and the manifest. Facts: the stack of
    each component (the script's stack candidates), the deployment unit, integration paths. Result — `decisions.md`
    (format — `/jdi-audit`, Phase 3a). The phase mark — `decisions`.
  - Phase 6 — a component's agent checks what needs the code: a DB schema per module, id types.
  - A mismatch — a finding with the column «ADR». `decision-violated` — one part departs, the decision holds
    elsewhere. `decision-outdated` — the whole scope departs the same way, and the code is newer than the decision. It
    is a question in the Phase 4 list; the team's answer sets the tag.
  - The decisions are context of the system threat model and of C2: a named gateway is a boundary an edge crosses.
  - None listed — the report says «decisions: not listed». It is not a failure.
- **System threat model** — per edge of C2: the trust boundary it crosses and what proves each side — the link question
  of `security.md` ("`design` mode — threat model"); zones — from the manifest; the project's decisions — context
  (`#decisions`); the perimeter — the infrastructure summary the run records (`audit.py pin`), judged by
  `approaches/process/security.md#front` (`modules/audit/skills/jdi-audit/SKILL.md`, Phase 5).
- **Component security** — the method of `approaches/process/security-audit.md` (B–D) on the component's clone, not a copy of it: the
  perimeter — the clone, scanners — done (phase 2), the report — `<id>/security.md` of the run, not a task folder of
  the component.
- **Component quality, tests, performance** — a review without a diff (`approaches/process/review.md`, `--all`): levels by the rules, no
  «inherited»; performance — slot `patterns` (`code-performance`, `performance`) of the component's stack; the
  patterns its code calls for — by its file names (`audit.py` `features`: money — `payments`, `idempotency`,
  `transactions`; a message broker — `async`, `outbox`), a line of `brief.md`.
- **Delivery inside a service** — deploy and CI files of a component not of role `infra` or `edge` (Dockerfile,
  compose, Helm, CI, supervisor, Ansible — `audit.py` `delivery_files`): a second pass by the delivery direction's
  checklist and tags into the same `review.md`.
- **Agent rules** — `brief.md` of the run, for every agent of phases 6–7: the findings table (a section per level,
  the header with «Fix»), the report's language — one sentence per cell, code and paths only in File and Line;
  reading — only the workspace (the clones, `{DF}`, the run's `decisions/` copy), not another project of the machine; env files with values — closed
  by the secret read deny: templates and the masked scanner findings, a test env file — «not checked».
- **Between services** — the direction checklist (slot `checklist`, `#between-services`, `#between-services-state`) on each edge and the tags of the
  security catalog (`approaches/process/security.md#catalog`); business invariants of the manifest — where each can break
  (`analysis.md`, "Invariants").
- **Personal data** — the candidates of `map/pd.json` (`tools/map/pd.py`: the project maps' fields and columns by the
  core dictionary `core/pd-fields.json`, per component and per edge); the flows — phase 7 by
  `security.md#personal-data`.
- **Old clients** — between two runs, a route a client component called and now gone or closed (`tools/map/system.py
  delta`): the rule — the mobile direction checklist `#api-compat`. It sees clients with a project map part; a mobile
  stack without one — the phase 6 agent.
- **Edge and infrastructure** — a component of role `infra` or `edge` is reviewed by the delivery direction's slots
  (`#edge` of its checklist for an edge).
- **Design** (dimension `design`, web and mobile components) — the assessment of a built product (slot `design.assess`,
  the design module's UX role): mode `live` — slot `ui.look` only with the phase 4 «yes» and a running app or the
  stand, else `code` and «not visually verified» (`approaches/process/ui-view.md`); the phase 4 list asks the product's
  priorities, confirms roles and key jobs, takes test accounts; `design.md` in the form `ux-review.md` opened by
  `## UX` (mode, roles, key jobs, main problems), «Opinion» and «Research plan» — in the report, not findings;
  findings — axis quality.
- **Findings** — one schema (`tools/findings/findings.py`): `merge` takes the tables of the components' reports
  (`approaches/process/review.md`, «Persistence»; columns by the header names, a level column or the section; a finding row not read — a
  warning), the finding tables of `cross/<group>.md` (Phase 7) and the rows `{tag, level, file: "<id>/<path>", line, what}` of `cross/findings.jsonl`, adds
  the id and the commit; a recommendation — `fix` (an optional column «Fix» of a report table, `fix` of a row), by
  the agents of phases 6–7; a fix that changes a contract with a side outside the audit (an API not in the manifest) —
  `fix` names what that side must confirm and the fallback on this side (a draft, the control removed); exceptions —
  the workspace's (`findings.py suppress <workspace>`, `audit.py decide`), an expired one opens the finding again; a
  level the team disputes changes only by a proof in `qa.md` of the run — `audit.py decide --level --proof`
  (`modules/audit/skills/jdi-audit/SKILL.md`, «Respond»).
- **Confirmation** — the statuses of `security-audit.md#confirm-by-test`: tests — in the clone; a run against the stand —
  only the manifest's `stand`, each run — the user's «yes» to the exact command (`core/principles.md#env-runs`);
  production — never. A [SECURITY] or [ERROR] finding stays at its level only with a test, a run on the stand, a reading
  rechecked by a second agent, or a level moved by `audit.py decide --level --proof`; any other goes to the report's
  section «Unverified and inexact» (`audit.py report`: no level, out of the counts, buckets, tables and tasks). Such a
  finding has no task: its proof — `audit.py decide --finding <id> --level --proof` (`audit.py tasks` lists the ids).
- **Secrets masked** in every result, diagrams rendered locally (`core/principles.md#results-masked`).
- **Untrusted repository** — a repository in the manifest is the user's system: listing it marks it trusted for the
  scanners only; git runs without the repository's programs — hooks, fsmonitor, filter drivers (`security.md#local-tools`);
  running its code (dependencies, tests, a build) — only on the user's «yes» per repository, asked with the first
  question after pin when a scanner runs the code (phase 1a), otherwise with the list (phase 4), in an isolated
  environment when there is one.
- **Budget** — the number of agents of phases 5–8 is estimated before them and asked with the list (phase 4); over
  `max_agents` of the manifest — more units per agent, not more agents; the agent counts of `approaches/process/security-audit.md`, C per
  component — within this budget.
- **Repeat** — a new run (its date, `-N` the same day), `pin` and `delta` against the previous run: new, fixed, open; the commits that moved. A finding whose file or line moved is matched by its tag and text, not counted as fixed and new; a level the method changed and a finding gone with the scope (its tool not run, a dependency folder) are counted apart, not as fixes.

## Performance

A section of the audit: the static part — phase 6 (slot `patterns` (`code-performance`, `performance`)); live data —
slow operations of the error tracker, the slow query log or statistics of the stand, EXPLAIN of hot queries — only on the
stand by «yes» (`core/principles.md#env-runs`). In the result — hot spots by component with the expected gain.

## Result

- **Scores** — 0–100 per component, per axis (security, quality, tests, performance) and for the system: 100 ×
  e^(−penalties/scale) — a long list keeps components apart, not all at 0; a penalty — by the open finding's level; a
  [SECURITY] not confirmed by a test or a run on the stand (`security-audit.md#confirm-by-test`) — a share; a
  [SECURITY] or security-axis penalty — times the exposure of the component's confirmed trust zone; the k-th finding
  of one tag in a component — decaying (one problem repeated); suppressed or outside the component (below) — nothing;
  the tests axis — not above the clone's tests fact (no tests, tests not run in CI). The system — the components'
  average weighted by role, a letter A–E; an open [SECURITY] caps the letter (component and system), the letter's cell
  names its tasks. Scores — in the evidence appendix, not the headline. The report gives the penalties summed by component and axis. Numbers — only `modules/audit/score.json`;
  the axis of a finding — by its tag in the catalogs (`modules/audit/score.py`).
- <a id="owner"></a>**Who fixes it** — the zone of a task: the component's team; DevOps — a deploy or CI file, a
  delivery catalog tag (in the score: it ships with the component); outside the component — the platform (the cause is
  in a shared package or the organization's kit, the same in every application: the team cannot close it in its
  repository) and a question to the product (the fix is a choice of behaviour, not a defect) — kept in view in a block
  of their own, no points and no letter cap (`score.json` `outside_owners`): a letter no work of the team can move reads
  as alarmist. Set by `audit.py decide` — the coordinator in Phase 10, the team's answer by `/jdi-audit respond`; kept
  for the next runs in the workspace's exceptions.
- **Recommendations** — `fix` of each finding.
- **Tasks** — `audit.py tasks`, a draft for the tracker: one task per component and tag, priority by the highest level;
  [SECURITY] first, then the links between services, then by level; sections by the component's role and stack; owner —
  `CODEOWNERS` of the repository, else the component; acceptance criteria and evidence per finding; quick fixes —
  effort S and [ERROR] or higher, or effort S in «urgent». Effort S/M/L — by the rule (`score.json` `effort_rule`:
  places and files of the task); the coordinator's changes — `audit.py tasks --set`: effort, a title by the problem's
  essence when the tag's name is wider, one cause in two tasks — `join`, a fix that waits for the other side — `needs`
  (not a quick fix, the effort marked), kept on a rerun; the zone — «Who fixes it». A finding's level — its tag's
  catalog row: an agent's row one step off its main level — `merge` takes the catalog's; two steps or more — a question
  to the coordinator (`merge --level <id>=catalog|<tag>`: the catalog's level, or a tag whose row holds the agent's level — never a level outside its tag's row, O-24). Output — `tasks.md` and `tasks.csv`
  (Jira CSV import, labels — the tag and the axis); nothing is written to a tracker.
- **Report** — `audit.py report [--lang ru|en]` → `report/report.pdf` (`modules/pdf`), stamped «confidential», the
  manifest's `recipients` in the header; the form — slot `audit.assessment`:
  - the main part, for management — slot `audit.assessment`, «The main part»: the card with the system's tiles,
    about the system (what, for whom, the components' purpose, key scenarios), the verdict, the components, the summary by direction (every appendix plus money, performance, between services;
    «Result» counted by `audit.py`), the strengths, the system risks, between services (the links' verdicts of
    `cross/*.md`: the bad links, the rest counted; the invariants), the plan by actions, the cost of inaction, scope and
    limits, open questions; not filled (a line in «Scope and limits») — a finding card's likelihood (no likelihood data), the plan's «done» criterion (the retest is the next run); the card's scenario and prevention — in the finding's description and fix; the words
    — the coordinator's `summary.json` (`modules/audit/skills/jdi-audit/SKILL.md`, Phase 10), required: without them — only a draft
    (`--draft`); the plan's rows — the bucket and term, effort and owner — in the tasks appendix; the tile of the
    findings by bucket;
  - the findings in three blocks by bucket (slot `audit.assessment`, `#triage`; the coordinator's moves —
    `summary.json` `triage`): «Срочно», «В бэклог», «Необязательно», each with the same direction sections (security,
    backend, frontend code, UX/UI, delivery, tests, personal data, between services), its findings by component (one
    problem in several places — one row; the secrets of the history — one table by repository) in the limits of its
    `#limits`, an empty section — «нет»; the findings outside the component — a block of their own after the system
    risks (whose, the task, the reason);
  - the appendices: the conclusions by direction (each direction's row and text), UX/UI (the «UX», «Scenarios»,
    «Opinion», «Research plan» of `design.md`, screenshots), tests (the tests fact, coverage), personal data (the map);
    architecture — C4, the project's decisions, every link between services, then each component's architecture
    (slot `audit.assessment`, `#component-architecture`: its C3, the layers' check level, its decision mismatches); the tasks «Срочно» and «В бэклог» (the rest — `tasks.csv`); the last —
    evidence and the run: findings by level, scores and the penalties by component and axis, checked commits, the
    delta, the scanners' output, everything not checked, the file of every finding (`findings.jsonl`: id, commit,
    file:line, source, confirmation), the precision of the previous run, the actual cost (`usage.md`).
- **System context** — `system/` of the workspace (`audit.py context`, also a finished report): components, links,
  invariants, open findings for `/jdi` tasks in the components' projects (`approaches/process/systems.md#context`); the
  last run replaces it and folds the projects' events its commits contain. A light run «context only» refreshes the
  links and invariants without a review (`modules/audit/skills/jdi-audit/SKILL.md#context-only`).
- **Clones** — deleted after the run (`audit.py clean`); `--keep` — on the user's word.
- **`result.md`** — the checked commits, the scores, findings by level and component, the delta, C4 files, the
  decisions checked and broken, the invariants table, «Not checked» (`core/principles.md#not-checked`), the report path.
