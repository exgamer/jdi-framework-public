# Git: branches, commits, MR

The organization's agreement — branch name, branch flow, commit format, tracker key — slot `org.git`; without the slot — branch and commit format as in the repository history (`git log`), base — the main branch. Review — MR acceptance, comment prefixes, disagreements — slot `org.review`.

> The model never does `commit`/`push` without explicit confirmation each time.

---

## Branches

- Branch name, base and branch flow — slot `org.git`. Without the slot — name as in the repository history (`git log`, `git branch -r`), task branch — from the main branch, review base — the same.
- A repository without a release branch (library package — section "Task in a library package") — task branch — from the main branch (`main`), review base — the same, tag after merge. Every commit, push and tag — by its own "yes".
- <a id="fallback"></a>The base branch of slot `org.git` is absent in the repository (`git branch -r`) — base and review base — the main branch, a line in the question list. Not so with `--hotfix` of `/jdi-fix`: the hotfix base from `org.git` is absent in `origin`, or there is no slot — stop and ask, no quiet main branch. Options, recommendation first: wait for the day's hotfix branch; make the base — the hotfix source from `org.git`, on «yes»; an ordinary fix from the task base. No tracker key — branch name — the task key (`{TASKS}/<key>`, a lowercase slug with a hyphen: `tariff-archive`), commit — the `org.git` format without the key.

## <a id="start-check"></a>Start check

The rule — `core/principles.md#start-check`; here — how.

- **When** — the first step of a route (Phase 0 / Step 1, a role run directly), before reading for conclusions. Again on a task resume. The session start hook runs the same check with a short time limit and puts its lines into the context. In a chain the coordinator checks; roles read the brief's «Checked state» (`role-chain.md#brief`). `/jdi-parallel` checks at the program level (Step 1 and `restart`). The choice — `parallel.py decide <name> "start-check: <choice> origin/<base>@<sha>"`. `parallel.py setup … --run` copies it into each stage's `answers.md`; a stage stops only on a new move.
- **Command** — `python3 {DF}/tools/git/sync.py <project root> --start [--base <base>] [--task <key>]`: `git fetch` only, nothing else changes. `--base` — from slot `org.git` when it names the main branch. Otherwise — `origin`'s default branch, then the first of `production`, `master`, `main`, `develop`. It compares HEAD, the local main branch and HEAD's upstream with the fresh `origin/<base>`.
- **Verdict** (show the lines as printed). Exit 0 — `up to date`, or `accepted` (the task's recorded choice, `origin/<base>` has not moved): one line `checked: <ref> @ <sha>`, go on. Exit 1 — `behind` — stop. Exit 4 — `not checked — <reason>` — stop. Reasons: fetch failed, no `origin`, main branch not determined, timeout; a stale local `origin/<base>` gives no verdict. Exit 5 — `not a repository` and no repository in the first-level folders — no check, no stop.
- **Root without git** — the first-level repositories are checked, in parallel, a shared time limit (`--timeout`). Significant: `--repo <dir>` (one), else the `Paths from:` repository of the task's `plan.md` (`--task`), else all; only those are printed. One line per behind or unchecked repository, at most 7, then `… and K more`; exit 0 / 1 / 4 as above. `--record` — a line per repository `<dir>:origin/<base>@<sha>`, `--release` frees all copies.
- **Stop** — until the user chooses: no conclusions, plan, report or performer agents (framework rules, `slots.py` — allowed). The choice, a recommendation in the question:
  1. **Update** — `git merge origin/<base>` or `git pull` (also `--ff-only`), each on its own «yes». A dirty tree (changes outside JDI files) — a question, not `stash`. A conflict — [`#conflicts`](#conflicts). Then the check again.
  2. **Read origin** — `--record origin --task <key>`: a detached worktree on the checked sha outside the project tree (line `worktree:`). The working tree and branch stay as they are. Roles get its path and sha in the brief's «Checked state». A task branch made from the fresh `origin/<base>` ends this: `--release --task <key>`, then «Checked state» is the branch commit. No task branch — `--release` at the route end. No task (a short answer) — `git show` / `git grep` on `origin/<base>`, no worktree.
  3. **Go on with local** — `--record local --task <key>` (no task — for the rest of the session); the result's `Not checked:` — `by a branch N commits behind origin/<base> (<sha>)`.

  `not checked` — retry, go on with local (3) or stop.
- **Record** — `--record` writes a `start-check:` line with the checked sha into «Decisions» of `{TASKS}/<key>/answers.md`. A resume with `--task` gives `accepted` while `origin/<base>` stays on it; a move — the stop again. `--record` without `--task` — exit 3.
- **Result** — names the checked state (`core/principles.md#checked-state`): the `origin/<base>` sha, or local HEAD with its lag.
- The task branch during the task — [`#sync`](#sync), not this check.

## <a id="sync"></a>Sync with the base

The base moves while the task is open; one heavy full run — after the sync, not before it. Base — slot `org.git`; no slot — the main branch.

- **Start** — `git fetch origin <base>`, the task branch from the fresh `origin/<base>` (`git checkout -b <branch> origin/<base>`), not from a local base branch that may be stale.
- **Method** — `git merge origin/<base>` into the task branch. A rebase — only when slot `org.git` says so and the branch is not pushed (`pushed: no` of `sync.py`); a pushed branch — never rebased.
- **During the task — a signal only**: the task code stays uncommitted until the final «yes» (`core/principles.md`, «Git»), so nothing is merged midway. At each wave boundary and before review — `python3 {DF}/tools/git/sync.py <project root> --base <base> --task <key>` (read-only, only `git fetch`; fetch failed — the local `origin/<base>`). Exit 0 or 1 — go on; exit 2 (a task file changed in the base, or a dependency manifest or migrations there) — a question to the user with its lines: merge now (a commit «yes» first) or at the end; recommended — at the end, unless a migration number or a contract the task uses clashes.
- **At the end** — review and the gates over the task files, then `sync.py`: exit 0 — the full run now, nothing to merge. Exit 1 or 2 — commit on «yes» → `git merge origin/<base>` on «yes» → conflicts: in the task's own files — the developer resolves them ([`#conflicts`](#conflicts); an agent edits the files, `git add` and the merge commit — the orchestrator, stop `subagent-git-write`), in others' code or migrations — a question to the user → **one** full run on the merged result (red — fixed, a new commit on «yes») → the push on its «yes», then the MR question only by [`#mr-open`](#mr-open).
- <a id="conflicts"></a>**A merge conflict** — resolved by intent, not by side. Read why each side changed the lines: `git log -p --merge -- <file>` lists the commits of both sides that touch it. Keep both intents in the result. A whole side (`--ours`/`--theirs`) — only after that reading. Intents clash (one side removes or changes what the other relies on) — a question to the user with both intents and a recommendation. Why: a side taken by default drops the other change silently.
- **The base moved again after the full run** (before push) — `sync.py` again; exit 1 — merge on «yes», then the affected run `selfcheck.py … --files <the «files:» line>` (the task files with the new base files), not a second full run; exit 2 (a shared file, migrations, a dependency manifest) — the full run.
- The push question (and the MR one, by `#mr-open`) carries the last `sync.py` verdict (`up to date`, or the merge done after it). No stop backs this: a stop sees the command text, not how far the branch is behind.

## Task in a library package

The project is a package others depend on: an SDK or stack core (signs — slot `sdk.self`), a shared library. Stack rules — by the package code, plus the release.

- **Version** — semver from the last tag in `origin` (`git ls-remote --tags origin`, not local `git describe`): a fix without behavior change — patch; a new setting or a changed default behavior — minor; an incompatible public API change — question to the user (major, or a new function next to the old one, O-29).
- **New behavior that opens access or data** (docs route, debug, detailed errors) — off by default, enabled by an explicit setting; empty or unrecognized value — off and a `WARN` to the log with the allowed values; its state — a log line at startup (`api-docs-exposed`, `approaches/process/security.md`).
- **CHANGELOG** — an entry in the file's own format (version headings as in the file); a behavior change — a separate note on what the consumer must do; no file — not created without asking. A new env variable — also in the package `README` and in the service template: `.env.example` and the docs where the setting is described (`approaches/process/impact-analysis.md`, "Tests, Swagger, config").
- **Branch and tag** — the package has no release branch: task branch from the main branch (`main`), review base — `main`, tag — after merge, on a main-branch commit; every commit, push and tag — by its own "yes" (`core/principles.md`, "Git").
- **Consumers** pick up the new version in a separate step after the tag — by a version bump in the dependency manager, not a local path override (stack specifics — slot `sdk.self-rules`).

## Commits

- Message format and task key — slot `org.git`. Without the slot — as in the repository history (`git log`).
- Type (when the format has types: `feat`, `fix`…) — by the main goal of the change, not the largest edit: accompanying refactoring, tests, configs, docs do not change it; an existing behavior changed — `fix` if it was a defect (not as intended), `feat` if the requirement changed. The same for an MR title (below).
- Description — what was done, no "comprehensive"/"as part of" — `core/style.md`, "Any text for people".
- One logical task — one commit (squash before merge if needed).
- Committed — code, tests, project docs (the project backlog `docs/backlog.md` too), `git add` by file list. Task artifacts `{TASKS}/<key>/` — by `.jdi/settings.json` `task_artifacts`, chosen by the user (`core/contract.md#task-folder`): `local` (default) — not committed: the line `/tasks/` of `.jdi/.gitignore` hides them, the stop `git-add-task-artifacts` (`core/guard.json`) catches any `git add` of the folder or of `.jdi` (a forced add, a nested repository without that line); `committed` — no such line, in the task's commit, by file list. A changed value — `install.sh --update` adds or removes the line.
- No AI trailers or signatures in a commit or MR description (`core/principles.md`, "Git"; stops `git-attribution`, `mr-attribution`).

## <a id="mr-open"></a>MR

- **Open** — only with slot `host.open`: after the push, the question «open the MR?»; on «yes» — the slot's command, the text verbatim from the draft in `result.md`. No slot — no question; the draft stays in `result.md`.
- **Title** — in the project's commit message format (slot `org.git`; without it — as the repository history), with the task key (no tracker key — without it, as the commit: [`#fallback`](#fallback)) and the type by the commit rule above: the MR as a whole, not a list of its commits; exactly one task per MR — changes of several tasks are split into several MRs, not listed in one title; a draft — the hosting's draft marker, the rest of the title already in the format.

MR description — what was done, why, which functionality it affects, link to the task (not «done» or «fixes»); text — `core/style.md`, "Any text for people". A visible UI change — screenshots before and after at a phone and a desktop width (the widths of slot `ui.look`, which takes them). The MR question names the files; the hosting module or the user attaches them. Why: the reviewer sees the change without running the branch. Before proposing the MR: build, analyzers and tests green on the final content — after the sync with the base ([`#sync`](#sync), `approaches/process/self-check.md`); no debug code, commented-out blocks or extra logs; documentation updated with the change (API description on an API change, docs on a schema, config or process change); the MR contents match the task — no unrelated changes. Review acceptance conditions, comment prefixes, author and reviewer duties, escalation — slot `org.review`; without the slot — comments by core finding levels (`approaches/process/review.md`).
