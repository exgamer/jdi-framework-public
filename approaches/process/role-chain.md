# Role chain

```
task → /jdi-analyst (requirements) → /jdi-architect (design + impact + plan) → [/jdi-security design]
     → /jdi-qa cases (test cases from requirements, before code)
     → /jdi-code (code + unit tests, in waves)
     → /jdi-qa tests (integration/e2e, regression over impact links)
     → /jdi-review (independent review of code and tests) ⇄ fixes (up to 3 rounds)
     → result (Definition of Done) → rules-log review
```

Bug fix — its own short chain `/jdi-fix`: analysis → developer (failing test, cause, fix, corrupted data) → check "the test failed before the fix" → review (`bugfix.md`, `skills/jdi-fix/SKILL.md`).

`/jdi` — the main entry point: first picks the request route — document opinion, short, full, or a bug to `/jdi-fix` ("Request route" below). Default — **auto mode**: discovery → one list of questions → result without stops. `/jdi --step` — stop after each role. Any step can run separately on a ready artifact.

## Auto mode

```
Phase 0  context: stack, request route (below), task type, key, previous session artifacts
Phase 1  discovery without questions: requirements, design + impact map + plan, threat model, test cases, environment pre-check, checklist `before-start.md`
Phase 2  ONE list of questions to the user (options + recommendation) + new-questions policy
Phase 3  answers → design/threats/plan; everything about rules → rules-log.md
Phase 4  working branch from the fresh base; development per plan.md — start when dependencies are ready (`planning.md`, "Team"), each task — a fresh agent with unit tests (a group of `plan.py groups` — one agent, `planning.md`, «Team»; `"pick": true` in the models config or the runtime default — its model by `models.py pick`, `models.md`, "Model per plan task"); gates after each task; statuses in plan.md; the base signal after each wave (`git.md#sync`)
Phase 5  QA: integration/e2e tests per qa.md, regression over impact links, run
Phase 6  independent review (separate subagent) → fixes → tests → review (up to 3 rounds)
Phase 7  sync with the base and one full run (`git.md#sync`); result: what was done, how checked, what not, decisions, deferred, usage (`usage.md`), a ready commit (not committed)
Phase 8  rules-log.md review: each line — to the framework / to the project / leave
```

Phase steps — `skills/jdi/SKILL.md`.

The user is needed to: answer questions, decide on the deviation log and confirm the commit; in a long task — also restart the coordinator session ("Session restart" below); a DB action from `core/principles.md`, "Database actions" — waits for "yes" ("New questions along the way" below); framework edits from the log review — a separate `/jdi` task in the framework's repository. After a session restart "continue" is enough ("Resume mark" below).

### Role context

- The coordinator (`/jdi`, `/jdi-fix`) only coordinates: each role and each development task is a separate agent with a fresh context (except the code A/B — [`#self-code`](#self-code)); what the coordinator reads and does itself — its SKILL.md, Phase 0.
- Agents — `agents/jdi-*.md` (installed by `install.sh <project>` into `<project>/.claude/agents/`); shared subagent rules — `subagent.md`:

  | Role | Agent | Tools |
  |---|---|---|
  | analyst | `jdi-analyst` | read, Bash, write artifacts |
  | architect | `jdi-architect` | same |
  | security engineer (`design`) | `jdi-security` | same |
  | QA (`cases` / `tests`) | `jdi-qa` | same + tests |
  | developer | `jdi-code` | read, Bash, edit code |
  | reviewer | `jdi-review` | read, Bash, write only `review.md` (no `Edit`) |
  | fact-checker (step `factcheck`) | `jdi-factcheck` | read, Bash, web, write only `factcheck.md` (no `Edit`) |
  | critic (step `critic`) | `jdi-critic` | read, write only `critique.md` (no `Edit`) |
  | UI design (slot `design.roles`) | the module's own roles | read, write their results (`ux.md`, `ui.md`, `design/`) |

  **Launch label** (`description` of the agent launch) — "Role: task · model": `Developer: T3 TariffRepository · sonnet`, `Reviewer: round 2 · opus`; the model — of `models.py pick`/`next` or the config (`models.md`); no models config — the runtime default (`models.md`, «No config»: Claude Code — `pick` by the row, the other roles `opus`), `· session model` — only on a runtime without a default. The spend report compares this mark with the model the agent ran on. No personal names for agents — not in labels, `plan.md` statuses (`in progress`, `done`), `qa.md`, `review.md`, `rules-log.md` ("Decided by" — the role), the result, code or git.

  All agents get four read-only IDE tools (`search_symbol`, `get_symbol_info`, `search_structural`, `lint_files`; names in the runtime — slot `nav.code`) — they work if IDEA is open with the task's project, otherwise grep (`code-navigation.md`).

  No agent has `Agent` — subagents do not launch subagents. The model of each role — per `models.md` (project config or the runtime default; the orchestrator names it at launch).
- Roles pass **artifacts** (`{TASKS}/<key>/*.md`), not retellings: everything the next role needs is in a file.
- <a id="brief"></a>Brief to an agent (what to read and how to behave — the agent knows itself):
  ```
  Project root: <absolute path> (paths below — from it; the session's current folder may be another one).
  Task: <key>; artifacts: {TASKS}/<key>/{requirements,ux,ui,design,plan,threats,qa}.md and design/ (those that exist; `/jdi-fix` — bug.md).
  Language: <`language` of .jdi/settings.json>.
  Checked state: <ref>@<sha> | <worktree> (the state you read — `git.md#start-check`, «Read origin» for the worktree; a lag accepted — into your `Not checked:`).
  Mode: <feature/refactor/migrate/concept | cases/tests | fix> (if the role has one).
  Spec: {TASKS}/<key>/spec.md (the user spec, if any: a file outside the project or chat text — copied there verbatim).
  Slot table: {TASKS}/<key>/brief.md (output of python3 {DF}/tools/modules/slots.py --project <project root>; roles reading stack rules — `skills/jdi/SKILL.md`, Phase 0; two stacks — both tables).
  Check module: <chain owner from the slot table> (when several check chains apply; pass it as --module on the check run and acceptance).
  Project map: python3 {DF}/tools/map/map.py index|show <project root> [module|file] (all roles, if built in Phase 0; `code-navigation.md`, "Project map").
  Project doc: AGENTS.md — loaded into your context by the runtime; not there — python3 {DF}/tools/project/doc.py show <project root> --role <role>; read before exploring (performers: you change what a section describes — update it in the same change, `project-doc.md`).
  Your task from plan.md: <id> (a group of `plan.py groups` — its ids in order, one result), files: <list> (developer). Base branch: <base> (reviewer).
  Handoff: {TASKS}/<key>/brief.md «Handoff», lines for <T> (developer of a row depending on done ones; `planning.md#handoff`).
  Context A/B: <arm> <T> and Context: .jdi/tmp/tasks/<key>/pack-<T>-context.md — … (developer: the lines `tools/context/ab.py arm` printed, as they are; `models.md`, «context-ab»).
  Artifacts by address (developer, QA `tests`; the reviewer and the roles writing the design read the whole): design.md — the sections of your row's «context» and «Layer contracts» (QA `tests` — also «Impact» for the regression) (python3 {DF}/tools/context/section.py {TASKS}/<key>/design.md "<section>"; `--list` — the headings), requirements.md — your AC, threats.md — your Th; a whole file — only when the address is not enough (one line why in the result).
  Fix review.md findings: <ids, e.g. R1, R3>, files: <list> (developer in a fix round, instead of a plan.md task).
  Done when: <AC ids the task closes — `AC:` mark of its plan.md row, short path — `AC:` line of state.md; fix round — the findings>; result — per your skill template.
  Check: <developer/QA — you run selfcheck.py <check root> --task <key> --base <base> --files <file1> <file2> --format before you finish (check root — the project root; a project of several repositories — the service repository root of `Paths from:` in the plan header, and the files from it) (the runtime holds your finish until it is green); files with integration tests (slot `verify.integration-files`, Go — build tag `integration`) — also the same run with `--integration`: both runs; the orchestrator accepts with selfcheck.py gate … --accept — it reads your last run, no new run; reviewer/critic/fact-checker — the orchestrator runs result.py check <role> <project root> <key>; codeless performer — the direction's verify command>; exit 0 — accepted: by checks, not by your word; you may run `result.py check <role> <project root> <key> --dry-run --answer <file>` on your own answer; stops (git, DB, writes beyond your files) are enforced mechanically.
  User answers: <…> (in full — {TASKS}/<key>/answers.md). New-questions policy: <a/b>.
  Permissions: DB — <yes/no; which DB and what exactly: migrations, tests recreating the schema, seeds>; "DB schema" approved — <yes/no> (developer and QA).
  Round: <N>, previous round findings: <ids R…>, changed files: <list>, state ref: <sha of the state before the fix, `review.md`, «Repeat round»> (reviewer, round 2+).
  Web: no (a model config exists, the role's model has no `web: true` — `models.py show`; `sources.md`, `#no-web`).
  ```
  A brief — to a new agent; continuing a finished one — only per `planning.md`, "Team".
- A file list in a command — separate arguments, each path written out: `--files a.php b.php`. Do not pass the list as one variable (`--files "$F"`; zsh does not split `$F`).
- Orchestrator temp files — in `<project root>/.jdi/tmp/` (ignored by `.jdi/.gitignore`), not `/tmp`.
- A role launched by the user directly (`/jdi-code`, `/jdi-review`…) works in the current session as usual.

### Request route <a id="route"></a>

`/jdi` picks the route in Phase 0 from the request, before agents (command names unchanged):

| Request | Route |
|---|---|
| assess a ready document (spec, design, plan, article), without asking to act on it or to shape the result for others | "Document opinion" below |
| a bug within the contract | `/jdi-fix` (`bugfix.md`, "Boundaries"); not merged with the short path |
| a security audit of a service | `/jdi-security audit` |
| an audit of a system of several repositories | `/jdi-audit` (direction module `audit`) |
| set a task, decompose an epic or describe a bug for the tracker (a person or `/jdi` takes it) — the text is the result, not the code | the `product` direction chain (`task.md`, `tech-task.md`, `decomposition.md`, `bug-report.md`), no code; `product` not connected — offer it (`slots.py` «not connected») |
| a file, a folder or text about the project's systems or the company's infrastructure — to keep, not a task | the coordinator itself by `systems.md` (no chain) |
| a small task — all signs of the short path | "Short path" below |
| everything else | full path: `/jdi` Phases 1–8 (slot `chain` — "Direction chain" below) |

In doubt — the larger route. Route and class — the first line of the question list ("short path: up to 3 files, no …").

User flags: `/jdi --full` — the full path always. `/jdi --short` — the short path even when a sign is broken, except hard stops (`route.py`, «--short: impossible»): a DB migration, a sensitive area, approval before code — then one line "short path impossible: <reason>" and the full path; an overridden sign — `answers.md` line "short path — user's choice: <sign>", one line in the result.

#### Short path <a id="short-path"></a>

Signs — all at once: up to 3 files of code (their tests do not count) in one module, no migration, no new API or event, no contract change (a breaking one — `impact-analysis.md`, "Backward compatibility"; an optional response field is not one), no sensitive area (`security.md`, "Sensitive areas"), no new dependency, no approval before code (`planning.md`, "Approval before code"). Also the limit of the developer's "small change" without `design.md` (`skills/jdi-code/SKILL.md`, Step 2). `/jdi` finds the files by name (`grep`, no reading code in full) and runs `python3 {DF}/tools/route/route.py <project root> --files <found> --text -` (the request on stdin): each sign, the route and whether `--short` may override; a contract change and the «small change» limit — by judgment.

Steps, in order:

1. The requested change is already in the code (`grep`) — report it with what is missing (test, docs) and ask, before any agent.
2. One list of questions (`skills/jdi/SKILL.md`, Phase 2 — on the task and the `before-start.md` items it touches) → answers into `answers.md`.
3. <a id="branch"></a>Working branch — per the Phase 2 answer (`{DF}/approaches/process/git.md`, "Branches", and slot `org.git`; a library package — from `main`), from the fresh `origin/<base>` after `git fetch` (`git.md#sync`); the tree must be clean — `git status --porcelain -- . ':!.jdi' ':!.claude' ':!.opencode' ':!AGENTS.md' ':!CLAUDE.md'` empty (JDI install files, task artifacts, the project doc and its bridge files — `project-doc.md` — do not count; also the bug test files from `bug.md`, "Test" — `bugfix.md`, "Boundaries") — otherwise a question, not a `stash`. Creating a branch needs no confirmation. Red base — lazy, no full run at the start (`{DF}/approaches/process/self-check.md`, "Running checks").
4. Who writes the code — `python3 {DF}/tools/context/ab.py code <project root> --task <key>` ([`#self-code`](#self-code)): `agent` — one fresh `jdi-code` (brief — "Role context" above: the task text instead of `plan.md`, expected files — also the `state.md` line `Files: <files>`, packs read it, and the line `AC: <criteria from the task text and answers>` for the brief's "Done when", `models.md`, "Rules pack"; the context A/B lines — `models.md`, «context-ab», `--id S`; without `design.md` — the "small change" of `skills/jdi-code/SKILL.md`, Step 2) → its result accepted ("Accepting a role result": `result.py`; then the orchestrator itself runs `selfcheck.py <project root> --task <key> --base <base> --files <its files>`, then `selfcheck.py gate --accept` over the same files — the gate reads that run; `--full` — once at completion, Phase 7); `self` — you write it.
5. Text for people among the `jdi-code` files (`.md`, `.txt`) — `facts.py scan --any` over them, exit 1 — `jdi-factcheck` ([`#facts-step`](#facts-step)).
6. Before review — the base signal `sync.py` (`{DF}/approaches/process/git.md#sync`); independent review (`skills/jdi/SKILL.md`, Phase 6, up to 3 rounds) → Phases 7–8 (result with the sync, deviation log).

<a id="self-code"></a>**The code A/B** (short path and `/jdi-fix`): `ab.py code` decides once per task (recorded in `{TASKS}/<key>/ab.json`; mode `.jdi/settings.json` `self_code`: `ab` — default, a stable half of the tasks, `on`, `off`; a compact orchestrator — `agent`). `self` — the orchestrator writes the code itself instead of the `jdi-code` agent: the same rules — `skills/jdi-code/SKILL.md` (Step 1 — the files it reads; mode `fix` — `bugfix.md`, «Steps», items 2–7, its sections of `bug.md`), the same file list and limits, unit tests with the code; then the same acceptance without `result.py` (no agent answer): `selfcheck.py … --files`, `selfcheck.py gate --accept`, for a fix — «the test failed before the fix»; before the first edit — the `Files: <files>` line in `state.md` (the gate checks the boundary by it; `/jdi-fix` — the files of `bug.md`); review findings and a red full run — fixed by you as well (`/jdi` Phase 6, Phase 7; `/jdi-fix` Phase 4), «Same developer» of `bugfix.md` — you again; `--step` — you stop where the developer would; the class only goes up as on the agent's way (a fourth file, a migration — the full path: the task leaves the A/B; a fourth code file in the `state.md` `Files:` line — the gate holds, `selfcheck.py gate`). The stops for agents (`agent: ^jdi-` — git writes, IDE edits, an artifact written by a command) and the `SubagentStop` gates do not cover you: the same prohibitions are yours (`core/principles.md`; and: code edits — only by the runtime's edit tools, not the IDE; a task artifact — not written by a shell command, `skills/jdi/SKILL.md#artifact-write`), the gates — your own `selfcheck.py` runs. The reviewer — always a fresh `jdi-review`. `python3 {DF}/tools/context/ab.py report <project root>`, «code» — tasks by arm (tokens, first-pass review, failed attempts) and the verdict; the user switches `self_code` by it.

No analyst, architect, security engineer or QA; the acceptance criterion — the task text and the answers. State file — `{TASKS}/<key>/state.md` ("Direction chain" below: the "Now" line, the lines `Kind: short` and `Size: <size>`); restart boundary — after the answers, after `jdi-code`, after each review round.

- The direction's `chain` slot — no short path: steps per the "Direction chain".
- `--step` — stop after `jdi-code` and after review.
- `jdi-code` files — the list from the answers to questions; going beyond it — a question to the orchestrator, not an edit (the project doc `AGENTS.md` and its bridge files — always allowed, `project-doc.md`).

The class only goes up: a sign broken along the way (the executor needed a migration or a fourth file, review found a sensitive area, the user said "full") — the task moves to the full path, what was done stays, discovery (Phase 1) — over the task and what was done. A full path is never downgraded to short. The threshold — per the metrics log (`tools/metrics/metrics.py`, kind `short`).

#### Document opinion <a id="opinion"></a>

One role — `/jdi` itself, without agents or a chain: read the document, check it against the core rules for its topic (spec — `analysis.md`, design — slot `architecture`, plan — `planning.md`) and against the project code, if any. Answer: strengths, risks, gaps, questions, recommendation. Edits neither the document nor code; `{TASKS}/<key>/opinion.md` — only on request; no resume mark. A request "and act on it" or to shape the result for others (a document, a report, a publication) is no longer an opinion: short or full path (a codeless result — the direction chain), before any writing or publishing; the document is the user spec (`before-start.md`, "User spec").

### Direction chain

The `chain` slot of the slot table (`core/contract.md`, "Task chain") sets the task's steps instead of the chain above; no slot — the chain above. Phases 0, 2, 3, 7, 8 — as is; steps `analyst`, `architect`, `security`, `qa-cases` at the start of the chain — Phase 1 discovery (before questions), the rest — after the answers, in order, each a fresh agent started after the previous step's result is accepted (no two steps in parallel, `factcheck` and `critic` too).

- Step — agent: a core role — per the table above (`qa-cases` and `qa-tests` — `jdi-qa` in `cases` and `tests` mode); a module's own role (slot `roles`) — the agent with its name, brief — per the template above. A codeless result — the step's files in `{TASKS}/<key>/`: to the reviewer — as a file list in the brief.
If the project has several independent check chains, name the active chain owner from the slot table in the step brief. Pass `--module <chain owner>` on selfcheck runs and acceptance. Finish each applicable chain separately.

- The step's level — how the result is accepted: `program` — `selfcheck.py` gates over what is affected, exit 0 (`self-check.md`, "Running checks"; `--full` — once after the last step, at completion; red — back to the same agent, as in "Accepting a role result"); `critic` — the role's report is written, its [ERROR] — fixed by the previous step's agent and the step repeated, up to 3 rounds (a round 4+ of any step — checked before the launch: only with the line `Review round N: yes` in `answers.md`, else stop and ask, `core/principles.md`, «Limit — 3 rounds»): a fresh agent, brief — round N, previous findings, files changed since; it checks the previous findings closed and only what changed, section "Round N" in the same file; [WARNING] — fixed in the same fix round or the result says why not, one line each; a fix that adds, changes or removes a fact (`S<n>`, number, quote) — `factcheck` repeated on the changed lines before the next round; before a `critic` or `review` step after `factcheck` — `python3 {DF}/tools/facts/facts.py verdict <project root> <key>`, exit 1 (the last verdict NOT VERIFIED, or a result line citing `S<n>` changed after `factcheck.md` was written) — `factcheck` again first (after a first NOT VERIFIED — fix the facts, then `factcheck`); `none` — not verified. No level — a core role is accepted as in `/jdi`, an own role — `none`. A `review` step in a chain without `code` — like `/jdi` Phase 6, but [SECURITY] and [ERROR] are fixed by the agent of the last executor step (not `critic` and not `review`), up to 3 rounds. `program` runs the active step chain. Without a stack, the project's own `verify.commands` take precedence when present.
- <a id="facts-step"></a>Whether a fact check is needed — mechanically: a chain without `code` and `factcheck`, an executor step accepted — `result.py check` runs `facts.py scan --any {TASKS}/<key>/ --changed` itself (`--changed` — results in project files) and prints a note: add a step `factcheck:critic` before the first `critic` or `review` after the executor (none — after it); in `state.md` — as a line. A chain with `code` — no: code is not facts.
- <a id="system-step"></a>Architect in a chain without `code` — by slot `chain.system-step` (filled by a development direction; empty — none of this): the analyst writes `Subject: system | other` (`analysis.md`, format; `result.py check analyst` rejects its absence), and at `system` the check prints a note — add the slot's step (`architect:concept`) right after `analyst`, in Phase 1 before the questions, a line in `state.md`; its ADR candidates and open questions go into the shared list. The step's `design.md` — by slot `architecture` (topic `concept`); a later `critic` checks the result against it too.
- State file of a chain without `architect` (with the `concept` step too) — `{TASKS}/<key>/state.md` (written by `/jdi` from the first step, before `analyst`: `result.py` tells the task's route by it): line "Now: step <role>, next step — …", task kind and size (spend accounting takes them in Phase 7); restart boundary — after each chain step.
- <a id="publish"></a>A codeless result of a form the tracker takes (slot `tracker.publish` filled) — in Phase 7 run its command without the write: the plan goes into the result, the write — on the user's «yes» for that plan.
- <a id="tracker-result"></a>The task came as a tracker key (slot `tracker.issue`) and slot `tracker.publish` has a command for the result back — in Phase 7, any chain (`/jdi-fix` — Phase 5, the same): the report's short summary (what is done, the branch and the MR, the checks, the backlog rows added) → `{TASKS}/<key>/tracker-comment.md`; the command without the write — its plan (the comment; the status — the one slot `org.tracker` names for a finished task, else none unless the user names it) goes into the report; the write — on the user's «yes» for that plan (a Phase 2 «yes» to it counts once, `skills/jdi/SKILL.md#permissions-ahead`).
- In the result (Phase 7, "how checked") — a line per step: role, level ("verified by program", "verified by critic", "not verified"), result. Definition of Done items about code and tests for a chain without `code` — "not applicable".

### Project backlog <a id="backlog"></a>

One queue of the project's work between tasks, in any direction — `docs/backlog.md`, written only by `python3 {DF}/tools/backlog/backlog.py` (`add`, `extend`, `merge`, `close`, `epic`, `order place`, `refine`, `set`, `import`; columns, types `task`/`debt`/`risk` and the order rule — its header): the coordinator reads and writes it, agents and hands do not edit the table. A project doc, not a task artifact: committed with the task's files (the team shares the queue).
- Start — Phase 1 before the first step (short path, a chain — the same): `backlog.py list <project root> --grep "<2–4 words of the task>"` (a row with any of them) — matching rows into the first performer's brief as «Known in the backlog» (a duplicate, a related debt or risk); the task is a backlog row (`/jdi B7`) — its title and source are the task text, `backlog.py set <project root> B7 --status taken --task <key>`. Then `backlog.py match <project root> --id B7` lists its epic and rows sharing a file outside it (marked). Phase 2 asks «take together?» with a recommendation. The scope grows only on the user's «yes» (`core/principles.md#fixed-end`). A row `--title` — the point and what to do, details stay in the source (`core/principles.md#brevity`).
- End — Phase 7 before the report (`/jdi-fix` — Phase 5, the same): the plan's «Deferred» and the result's deferred items — `add --type task --source <key>`; found outside the change — [SECURITY] and [ERROR] `add --type debt --level … --source <key>`, [WARNING] — the report's list, added on the user's «yes» (`core/principles.md`, «Found outside the change»); a risk the task accepted (a limit, an assumption) — `--type risk`; the task's result files of a form slot `backlog.source` reads — `backlog.py import <project root> <file>`; a taken row and a row the task closed along the way — `close <id> --task <key>` (status `done <key>`). `add` checks related rows first. Candidates — exit 2; then `--merge <id>` (the same work) or `--new "<why not a duplicate>"`. `--epic` puts the row in its epic. A row that grew — `extend`; two rows of one work — `merge`. The report names the rows added and closed.
- Signal `backlog-unrefined` (session start): the queue grew since the last refinement. Propose `backlog.py refine <project root>`: proposals by group, nothing written. Apply them and run `refine --done` only on the user's «yes».
- A tracker connected (slot `tracker.publish`): rows go into it by the slot's command on the user's «yes» for its plan ([`#publish`](#publish)); the issue key — in the row («Tracker»), not in a second file.

### Systems map <a id="systems"></a>

What the project talks to and the company infrastructure — `docs/systems.md` and the infrastructure summary, kept by `python3 {DF}/tools/systems/systems.py` (procedure — `systems.md`).
- A request to link this project to a named local project — `systems.md#link-by-name`.
- Start — Phase 1 before the first step (short path, a chain — the same): `systems.py show <project root> --grep "<2–4 words of the task>"` — rows into the briefs of the analyst and the architect as «Known systems»; none — no line. Its block «System context» (a project linked to an audit, `systems.md#context`) — into the briefs of the analyst, architect, security engineer, QA and reviewer; an urgent finding in it — a question of the Phase 2 list (take it into the task or not).
- End — Phase 7 before the report: links of `design.md` «Impact» and «Contracts» to other systems not in the map — proposed rows in the report, written on the user's «yes» (`--source design:<key>`). A project linked to an audit — `systems.py audit-event <project root> --task <key> [--closed <keys>]` after the last commit-ready edit; `--closed` — the audit keys of the findings the task fixed (the block's keys, the taken backlog rows of an audit source); its lines «context: links changed … check the invariants» and «findings closed» — into the report.

### New questions along the way

The user picks the policy in Phase 2: **(a) default** — decide by the recommendation, record in `rules-log.md` and the report; (b) defer the affected piece, finish the rest, the question — into the result. Work as a whole does not stop on a new question. Exception — what needs approval before code (`before-start.md`, table row 9) or changes an external contract (a breaking change — `impact-analysis.md`, "Backward compatibility"; an addition that does not break old consumers, e.g. a new response field, is not a change): such a piece is always deferred until the answer; a DB action from `core/principles.md`, "Database actions" (bulk operations, cleanup, schema/migrations) — stop at that point until "yes" (a Phase 2 «yes» naming that very action counts, `skills/jdi/SKILL.md#permissions-ahead`).

### Autonomy <a id="autonomy"></a>

`python3 {DF}/tools/guard/guard.py autonomy <project root>` — two switches of `.jdi/settings.json` «autonomy», both off by default. **`permissions: full`** — the runtime's permission prompts and `ask` stops pass, except the stops it lists (`network-upload`, `db-volume` by default); questions unchanged. **`questions: recommended`** — project questions are not asked: Phase 2 shows no list — each item (branch, DB schema, backward compatibility, parts, the new-questions policy — (a)) takes its recommendation, verbatim into `answers.md` with the source «recommendation (autonomy)», then Phase 3 at once; a new question along the way — (a), without the exceptions above; a stage of a program — instead of `parallel.py ask`, `parallel.py decide <program> "<stage>: <question> → <recommendation>" --stages <stage> --who recommendation`; the result — section «Decided by recommendation without you», each such decision. Still asked: commit and push (`core/principles.md`, «Git»), the deviation log review (statuses — only by the user's answer, `core/rules-evolution.md`, «Review at the end of the task»), a DB action on data that is not test data (`core/principles.md`, «Database actions»: deletion, bulk edit, schema recreation; a test DB and one's own throwaway container — not asked), scope beyond the task's criteria (`core/principles.md#fixed-end`), a question without a recommendation — collected and asked as one list at the end while the rest goes on.

## Coordinator: resume and restart

Shared by the coordinator commands `/jdi` and `/jdi-fix`. What each has of its own — restart boundary, the "Now" line file, mark flags — in its SKILL.md.

### Route end <a id="route-end"></a>

`/jdi` Phase 7 and `/jdi-fix` Phase 5, one order: `session.py spend …` → write `{TASKS}/<key>/result.md` → `health.py <project root> --task <key> --write` (it writes «Signals» into `result.md`; no file — it says so) → `result.py final`. Then the commit and push questions and, with slot `host.open`, the MR question (`git.md#mr-open`).

### Code navigation

At the start — check IDE access, if unavailable say how to enable it: slot `nav.code#startup` (no slot — no check, `code-navigation.md`). Does not stop work: without the IDE roles use grep; in the question list — an info line, not a question; no re-check.

### Resume mark

The key is determined and the task stays in its command — `python3 {DF}/tools/resume/resume.py set <command> <key>` (command flags — `--flags "…"`): after a session restart (`runtime.ops`, "restart with resume") the hook (`install.sh <project>`) offers to continue — "continue" is enough for the user. At the end of the task run `resume.py done <command> <key> --note "<commit or decision>"`. It removes the mark. It writes `Now: done — <note>` into the task's state file (`plan.md`, `state.md` or `bug.md`). The language label is kept; a repeat does not duplicate. Do not write the line by hand. A mark whose session is alive elsewhere (the hook and `resume.py list` say «runs in session <id>») is not continued from another session. A task dropped before its result (the user abandons it; not a move of the same key to another command — that command records it) — first its spend: `python3 {DF}/tools/usage/session.py spend <project root> --task <key> --outcome stopped` (else its agents never reach the metrics; `tools/health/health.py` names such a task — `spend-not-recorded`), then `done`; resumed later — its next spend replaces these rows (`usage.py --write`: one set of rows per key). Every `resume.py` call (`set`, `done`, `list`) — with `--project <project root>` (the current folder may be another repository, e.g. the framework's). A command without a task — `resume.py list` and the task journal `python3 {DF}/tools/journal/journal.py status <project root>` (statuses by artifacts): one unfinished command — continue it (not yours — call its skill), several — ask which, none — show journal tasks except "Done" and "no status" and ask for a task.

### Accepting a role result

An agent's result is accepted by checks, not on its word. <a id="role-names"></a>Role names for `<role>` of `result.py` and `models.py`: `analyst`, `architect`, `security`, `qa-cases`, `code`, `qa-tests`, `review`, `factcheck`, `critic` (`core/contract.md#chain`), or a module's own role — its agent name (slot `roles`, `jdi-<name>`); another name — exit 2 with the list.
- **empty** — first, after each role: `python3 {DF}/tools/guard/result.py check <role> <project root> <key>` (developer — with `--id <T>`, its plan row or group id; short path — without: the task key, as the gate writes), the agent's final answer on stdin; exit 1 (what it checks — its docstring: answer, artifact, template, qa/threats coverage, report verdicts) — an error, not a result: the next step — `models.py next` (`models.md`, "Escalation"). A runtime hook may catch it earlier (`runtime.ops`, "gates at role completion") — it does not replace this check;
- **accepted** — the result follows the role's template with all mandatory parts (`subagent.md`, "Summary to the orchestrator"), the role's artifact is written (task status in `plan.md`, `qa.md`, `review.md`, `bug.md` — whichever the role has), for a developer — gates passed: the orchestrator itself runs `python3 {DF}/tools/selfcheck/selfcheck.py gate <project root> --task <key> --files <task files> --accept` — exit 0 (`self-check.md`, "Running checks", "Developer role gates"; a green run on files no edit changed — not accepted, a task with nothing to edit — `--no-edits`; a fix round of review findings — `--fix-review` with the brief's files); not 0 — the next step by `models.py next` (`models.md`, "Escalation"); the run has a "foreign" line (failures in other agents' files, the gates do not hold) — a question to the orchestrator, not a cut-off; an "expected" line (a planned break, `planning.md`, "Waves") — accepted, the gates of the tasks named there own it. An environment hook (`runtime.ops`, "gates at role completion") does not replace this check — it may be absent;
- **cut off** — a result without mandatory parts or ending mid-word (no closing `Not checked:` line — `result.py check` finds it), or the environment reported a stop on a limit (`runtime.ops`, "agent cut-off"): not a result. Look at what was written (artifact, `git status`); the next step — `models.py next` (`models.md`, "Escalation"): `retry` — continue with the same agent (`runtime.ops`, "continue an agent") or a fresh one from what was written. In the report — "not finished, done: …".
- **A rename task accepted** — the old names of its «old → new» pairs searched in the task artifacts (`grep -rn "<old>" {TASKS}/<key>/`): `design.md` and not-done rows of `plan.md` updated to the new names (done rows — history, kept), before the next task is launched on them.
- <a id="one-line-fix"></a>**A one-line artifact fix** (a stale number or name in a role's artifact, a review finding of that size) — the orchestrator edits it itself, not a role run and a review round. Condition — a mechanical check proves it (grep, the module's `verify.py`, `plan.py check`). Code and a changed decision — back to the role. A plan row for a small edit — `planning.md#small-edit-row`.
- **«shared component?» before the code** (a developer about to copy a mechanic from another package) — answer before it continues: a shared-package task first (the developer waits or takes the rest of its task), or «stays local» with the reason in `rules-log.md`. A small helper the developer copied (`subagent.md`) — a `sync:` line in `delta.md`, the «shared mechanics» row at the stage end; no stop.
- **«shared component?»** in a developer's result — a mechanic others will need: decide before the next wave (the architect if it changes the design): a shared-package task before its next users and the developer's private copy moved there, or «stays local» with the reason in `rules-log.md`; not left unanswered (`planning.md`, «Shared technique»).

### What is running

A coordinator reply after which agents or runs continue ends with a line about them — each agent with its model, and with `pick` the reason in a few words (`T5 · sonnet: 4 files, within its limit`; `T94 · opus: not checked`); otherwise — a line that nothing is running and it is the user's turn; line form — `runtime.ops`, "what is running".

### Session restart

A runtime with a pre-action hook does not let you launch a role over the threshold or after compaction (`session.py restart-stop`; Claude Code — `hooks.py pretool`): a denied launch «JDI: restart before the next role» — do steps 1–3 below and the step it names (a program stage — `parallel.py restart-request`; under a self-restarting runtime — `resume.py ready`; else step 4) now, not later. At each boundary of your command: `python3 {DF}/tools/usage/session.py context <project root> --task <key>` (takes the project's newest session; another one open — `--session <your session ID>`). Its `spend:` line compares the task's spend so far with similar tasks; «over 2× the similar tasks» — one line to the user with options (continue, cut the scope, stop) before the next phase, not silence. The size comes from the runtime slot `runtime.context`; restart — context over 250K tokens or 70% of the window (whichever is less), or already compacted. No slot or it failed — restart by counter: every 6 boundaries; session model window (card) under 128K — 3, under 32K — each. The line ends with `restart: yes` or `restart: no`; on `yes`:

1. Check everything is written: `answers.md` — including everything the user said in chat along the way; statuses, role results and `rules-log.md` — in their artifacts; in the restart message — one line on what was written to `answers.md` since the last restart.
2. Check no agent is running.
3. Write the line "Now: <place>, next step — <what>" into your command's state file: from the line start, no markup, place — `Phase N` or `step <role>` (read by `tools/journal/journal.py`; in `plan.md` checked by `plan.py check`). It is the only one and **replaces** the previous one: no new one below, no free-form "State as of …" sections; details — in statuses and artifacts.
4. Tell the user why a restart is needed — by reason: compaction — "The context was already compacted (or soon will be) — after compaction I keep the framework instructions only as a retelling and may get the rules wrong. A restart is needed to load them again in full."; threshold — "My context is <N>K tokens: each of my steps re-reads it in full, and the task gets more expensive from here. A restart resets it to ~50K."; counter — "The runtime does not report my context size; after <N> steps I restart so as not to lose the rules to compaction.". Then: "Everything is written, no agents are running: a new session (`runtime.ops`, "restart with resume") and "continue" (without the resume hook — the command with the key) — I'll continue from the "Now" step".

<a id="self-restart"></a>**Self-restart** — after step 3: `python3 {DF}/tools/resume/resume.py ready <command> <key> --project <project root>`; «auto restart: on» (the runtime restarts itself — `runtime.ops`, «restart with resume») — step 4 in one line with the reason, then end the turn: the context is cleared and the command typed again; «off» — step 4 as written.

A stage of a parallel program (`Parallel program:` in its prompt) — instead of step 4 and `ready`: `parallel.py restart-request` and end the turn (`parallel.md`, «Stage session»); it restarts itself the same way when the runtime can.

Compaction already happened mid-phase — launch no new agents, wait for the running ones, record their results and offer a restart; a runtime with a pre-action hook then allows nothing else: reading, the task records (`{TASKS}/<key>/`, `.jdi/parallel/<name>/`, backlog, `rules-log.md`), one call of a restart script — `resume.py`, `session.py`, `result.py`, `journal.py`, `selfcheck.py gate`, `parallel.py restart-request|mark|status` (`session.py compact_stop`; no resume mark needed). The new session goes through Phase 0 again: rules are read in full. Compact mode (`models.md`, "Compact orchestrator") — first re-read `.jdi/pack-orchestrator.md` in full: the summary does not carry it.

## Artifacts

In the project: `{TASKS}/<task-key>/` (`core/contract.md#task-folder`) (key — the tracker task number or a short slug).

| File | Who writes | Format |
|---|---|---|
| `requirements.md` | analyst | `analysis.md`, "`requirements.md` format" |
| `design.md` | architect | `planning.md`, "`design.md` format" |
| `threats.md` | security engineer | `security.md`, "`design` mode — threat model" |
| `answers.md` | `/jdi` | "Decisions" — the user's answers, "Preferences" — what was said along the way; verbatim, immediately, by Edit (`skills/jdi/SKILL.md#artifact-write`) |
| `plan.md` | architect; `threats: Th…` in "context" — security engineer; task statuses and the "Now" line in the header — `/jdi` | `planning.md`, "`plan.md` example"; the "Now" line — "Session restart" above |
| `state.md` | `/jdi`: short path and a direction chain without `architect` | the "Now" line, task kind and size ("Direction chain" above) |
| `qa.md` | QA: cases — before code, coverage — after | `testing.md`, "Levels" |
| `review.md` | reviewer | `review.md`, "Report"; repeat rounds — as "Round N" sections |
| `rules-log.md` | all roles (subagents — via the orchestrator) | `core/rules-evolution.md`, "Task deviation log" |
| `bug.md` | `/jdi-fix` and the developer | `bugfix.md`, "`bug.md`" |
| `result.md` | `/jdi`, `/jdi-fix` | `skills/jdi/SKILL.md`, Phase 7 |

An artifact is the source of truth for the next role. The design changes along the way — `design.md` changes, not only the code.

## Definition of Done

A task is "done" when everything is met (what is not — in the result with a reason):

- [ ] Each acceptance criterion AC* from `requirements.md` is covered by a test (unit / integration / e2e / one-off check — per `qa.md`, level rules — `approaches/process/testing.md`) and the test is green.
- [ ] New logic is covered by its author's unit tests; regression over "is kept" links — green.
- [ ] Build, linter/static analysis, all tests — green in a full run, one, after review and the last edit — on the merged result when the base moved (`git.md#sync`) (orchestrator; red — as in Phase 7 of `skills/jdi/SKILL.md`; `core/principles.md#only-needed`), output attached; dependency vulnerabilities — if the task changes their files (`self-check.md#deps-audit`).
- [ ] `threats.md` measures are implemented and covered by the negative tests from their rows (`approaches/process/security.md`, "`design` mode — threat model"); links from "Impact" are accounted for; performance requirements (slot `patterns` (`performance`)) and concurrency (slot `patterns` (`concurrency`): decisions from "Concurrency" implemented and covered by tests with parallel requests; Go — `go test -race` clean) are met.
- [ ] Independent review — PASSED (0 [ERROR], 0 [SECURITY]); new files — within their layer's contents (slot `structure`), review checked this (`file-wrong-location`).
- [ ] Documentation: Swagger regenerated on API change (the generator cannot run — "not regenerated" with the error, annotations checked by review; stack form — slot `structure`); new env/config described (`.env.example`/README); migrations backward compatible, rollout order and rollback described in `design.md` "Rollout and operations".
- [ ] No debug code, commented-out blocks, AI-ish comments or "AI filler" in texts for people (`core/checklist.md#no-debug-output`, `#comments-text`), no unrelated changes outside the task.
- [ ] Project doc `AGENTS.md` — `tools/project/doc.py check` clean, updated where the task changed what it describes (`project-doc.md`).
- [ ] `rules-log.md` filled; the result (`result.md`) with branches/commits per the regulation — ready for the user's confirmation.

## Rules for all roles

Before work — `core/principles.md` and your stack's rules: a gap or dispute — stop and discuss ("Gaps and disputes"), questions — as plain text, DB actions and commit/push — on "yes" for each ("Database actions", "Git"). In `/jdi` auto mode a gap during discovery — into the shared question list, along the way — "New questions along the way" above.
