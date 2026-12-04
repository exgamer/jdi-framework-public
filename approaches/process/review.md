# Code review

Procedure for `/jdi-review`. Stack parts live in stack modules, taken via slots (`core/contract.md`); what to load — `skills/jdi-review/SKILL.md`, Step 2.

---

## Review goal

```
/jdi-review                         # changed files (git diff HEAD)
/jdi-review --staged                # staged only
/jdi-review <path>                  # file or directory
/jdi-review --module <name>         # module
/jdi-review --all                   # whole project
/jdi-review --mr <id-or-url>        # MR (hosting module)
/jdi-review --mr <id-or-url> --no-post  # MR, the report only — nothing into the MR
/jdi-review --security-audit [path] # = /jdi-security audit [path] — see approaches/process/security-audit.md
```

Files under review — every changed file of any type, except `vendor/`, `node_modules/`, lock files (`go.sum`, `composer.lock`, `package-lock.json`…; their drift — «Beyond the diff», item 7) and names of slot `structure.rebuildable`. Rules for a file — by its stack or direction (the slot table of its module); a file no module covers — by core rules, said in the report.

**`--mr <id-or-url>`** (MR — merge request, in GitHub — PR; hosting operations — slots `host.*`, `core/modules.md`, "Hosting module"):
1. MR — per slot `host.mr`: number from the link, source branch (`<source>`) and target branch (`<target>`).
2. No slot (no hosting module, no CLI or not authorized) — say so, ask for the MR branch and its target branch (not named — per the organization's branch flow, slot `org.git`; no slot — the main branch).
3. `git fetch origin`.
4. `git diff origin/<target>...origin/<source> --name-only`, filtered as «Files under review» above.
5. **Local HEAD is not necessarily the MR.** Compare `git branch --show-current` with the source branch; say what is being checked. Fixes — only on the source branch (`#fix-branch`).
6. **Base — this MR's target branch**, not the default (slot `org.git`).
7. **Open threads** — per slot `host.threads` (fields — `mr-threads.md`, "Thread"; no slot — the block is skipped, noted in the result); comment prefix — per the review agreement (slot `org.review`; no slot — by content, `mr-threads.md`, "Prefix"). Do not duplicate what reviewers already wrote; check **whether the comment is resolved in the current HEAD** — unresolved ones in a separate block "Open reviewer comments" (prefix, file, essence). Handling others' threads — `/jdi-mr` (`mr-threads.md`), not here.
8. After the report — «Publishing to the MR» (without `--no-post`).

No files — "No files to review", stop. Otherwise print the file list.

## Independence

In the `/jdi` chain review is done by **a separate subagent without the development context** (read only). Code **and** tests are reviewed: changes relative to the base branch from the brief, including uncommitted ones (`git diff $(git merge-base <base> HEAD)` + new files: a base that moved ahead does not mix in foreign commits), and the task artifacts. A codeless direction chain result — "Document review" below.

## Order

1. Load the rules per `skills/jdi-review/SKILL.md`, Step 2; `{TASKS}/<key>/design.md` exists — check the code against it (a divergence without a line in `rules-log.md` — tag `design-not-matching-code`), and new diff files — against the layer's contents and path in slot `structure`: checking against `design.md` does not replace this, a component-type file not in the layer's contents — `file-wrong-location` (an auxiliary file per slot `conventions`, anchor `file-paths`, if the stack has it — not a finding), even if `design.md` or `threats.md` say so; `threats.md` exists — check that each measure is implemented (no — a finding with the threat's tag, level per the catalog); `threats.md` and `design.md` themselves (incl. measures "for later tasks") — check against the layer rules (slot `security`, "Measures by layer", `legacy-refactor.md`, "What carries over from legacy") in the first round and in a round where the artifact changed: a finding with the same tag and level as in code (measure `exists:` in Request — `request-queries-db`), legacy carried over against a rule — `legacy-pattern-copied`; an artifact finding after the code that does not affect the remaining waves and security measures — marked "report only" (same level; a violation in code — its own finding); refactor/migrate — check each difference from legacy in the diff against `legacy-diff.md` (`python3 {DF}/tools/legacy/legacy_diff.py show <project> --task <key>`), no row — `legacy-diff-unrecorded` (`legacy-refactor.md#legacy-defects`); the project has a review checklist (`docs/code-review-checklist.md` etc.) — it takes priority. Known disputes (`core/decisions.md`) — record as a dispute, not a finding.
1a. **Correctness** — the change does what its requirement or contract says: conditions, boundaries (off by one, empty, maximum), error branches — `logic-error`; the task's tests and tests the diff touches pass (in a task — the `selfcheck.py` journal, directly — the stack's test command over them) — `tests-failing`.
2. SDK/core — only for the affected layers/packages (`sdk.topics` slot topics: Go — by layer, PHP — by topic).
3. Read the files; on a partial review — also neighbors in the same module (handler → request/response/mapper/routes; infra repository → interface in the domain).
3a. **Inherited violation** — something that was in the file before the task and was neither written nor rewritten by it (not in the diff): **[WARNING]** marked "inherited" with a line for `rules-log.md`, not [ERROR] and not a reason for a review round; not fixed along the way. The task rewrites that scenario (code in the diff) — level per the rule. Exception — security: level per the security catalog (`approaches/process/security.md`) always. Review without a diff (`<path>`, `--module`, `--all`) — 3a does not apply, levels per the rules.
3b. **Project practice does not cancel a security finding.** "That's how the project does it", neighboring code does the same — not an argument: a finding per the security catalog keeps its level (inherited code too, item 3a). A line in «Project rules» of the project's `AGENTS.md` that accepts this risk does not remove the finding: a [SECURITY] rule is not overridable (`core/contract.md`, «Rule override»). Quote the line — the finding stays in the report with its level and verdict (item 3a), marked «accepted risk: <quote>».
4. Check the file location (slot `structure`; Go — also slot `review.checks`, "File location check").
5. **Security** — `approaches/process/security.md` ("How to apply in review", "What stands in front of the service", "Measures by topic") and slot `security` (the direction's "Measures by topic", the stack's "Signs in code"), regardless of file type.
6. Stack rules (known disputes — slot `review.checks`, "Known disputes", if the section exists); payment paths — each item of slot `patterns` (`payments`) explicitly, result in the report even without violations.
6a. **Performance** — per slot `patterns` (`performance`; a web client — `web-performance`); **concurrency** — per slot `patterns` (`concurrency`; a web client — `web-data`, «Races», and `web-optimistic`) (tags from there).
6b. **Transactions** — per slot `patterns` (`transactions`) (O-8): when needed and when not, the check before the write, what is inside `fn` (Go), side effects after commit. Tags `multi-write-without-transaction`, `needless-transaction`, `tx-bypassed-by-service`.
7. Reinvention and nonexistent API — per slots `sdk.capabilities` and `sdk.reference` of the project's version (`sdk-reimplemented` — Go, `repository-reinvents-core-helper` — PHP; calling an API absent in the project's version — `api-not-in-version`).
8. Checks beyond the diff (slot `review.checks`) — on a diff/MR review; with `--all` — only the mechanical checks listed for `--all` at the start of the section (commands — slot `review.checks`), over the whole project; the rest (list drift, data under migration, MR hygiene) need a diff. **Impact:** for each changed symbol/route/event/table/enum — search for usages; `design.md` exists — check against "Impact". A change with an unaccounted usage — `impact-unhandled-usage`. The diff changes a contract (`impact-analysis.md`, "Backward compatibility": API, event, table or cache format for others; an addition that does not break old consumers is not a change, a breaking one is) — `design.md` "Contracts" has the user's answer and the code follows it; no answer — `contract-change-unasked`, review without `design.md` — the same tag with the text "check whether the contract change was approved" (this case's level — in the catalog).
9. Block **"Not covered by rules"** — what the code does that the rules do not cover; options + recommendation, not the author's error; each topic — a line in `rules-log.md` ("Persistence"; a subagent — a line in the result, the orchestrator writes the log).

## Beyond the diff — shared by stacks

Mechanical parts — `lint.py` line rules (`grep:*`; candidates are decided by slot `review.checks`); here — the rule itself (O-12). On a diff/MR review — all items; with `--all` — only the mechanical ones (items 1–2a).

1. **Storage queries outside Infrastructure** (slot `architecture` (`layers`), `service-direct-db-query`).
2. **Repeated format handling** and **array index without a check** (PHP) (`core/principles.md`, `duplicated-format-logic`; slot `conventions`, `#array-key`).
2a. **Concept copies and importing another domain** — enum value sets, imports of other domains, `Common` dependencies (slot `architecture` (`modularity`), "Shared business glossary"; `duplicated-enum`, `common-with-logic`).
3. **Drift of hardcoded lists.** First `python3 {DF}/tools/impact/impact.py <project> --base <MR base>` (enum values, env variables, removed and changed declarations, removed routes, changed response codes vs Swagger and tests — findings and candidates); an allowlist or set it does not see — grep for the old set: validations, Swagger `enum`, frontend dictionaries, `switch`/`match`/mappers. Out of sync — `enum-list-drift` listing the places (`impact-analysis.md`).
4. **A new status without a consumer** — show who handles it (cron, consumer, transition); none — `status-without-consumer`.
4a. **Migration = approved schema.** Each new or changed migration in the diff is checked against the `design.md` "DB schema" section (tables, fields, types, NULL, default, indexes, FK, uniqueness) and against the "yes" in `answers.md`. A DB structure change absent from "DB schema", or not approved — `schema-not-approved`; without `design.md` (MR review without artifacts) — the same tag with the text "check schema approval" (this case's level — in the catalog) (slot `patterns` (`migrations`), "DB schema"; what to approve — slot `org.approval`).
5. **Data under a behavior migration.** A new `NOT NULL`, enum value, cast/type, FK — first look at what is in the column (DB query locally — the command in the stack file). A value outside the enum breaks **reading**, not only writing. The local DB is not prod: dirt possible only there — say so and assign the check to the author; "locally clean" is not a check.
6. **Stack tools** run over the diff files (build, linter, static analysis, tests); **framework rules** — the stack module's `lint` slot command: `{DF}/tools/lint/lint.py <go|php> <project> --base <MR base>` with the slot's flags (PHP — `--sub`, `--container`; the profile — by the project's modules; `{DF}/tools/lint/README.md`): a finding — under its rule's tag from the "Remaining — check by eye" list at the end of the output, level — per the catalog; the domain list in the run output — all project domains (otherwise — a run finding). **A run that reached the end prints the list "Remaining — check by eye" (from the stack modules' rule tables — RULES.md in the module's lint/, format — `{DF}/tools/lint/RULES.md`; no need to open the table): for rules in the list only their remainder is checked by eye** (e.g. "domain without DB": the tool checked imports of `gorm`, `database/sql`, `pgx`, other clients — the reviewer). Only **the part of the item** that is in the table is reduced: other parts of the same checklist item (and items not in the table) — by eye in full. Did not start, crashed, the domain list in the output does not match the project's domains, or the rule is not in the list (output "the run did not reach the end — no remainder") — the whole item, as before; the run switched to `--tests=false` (project tests do not compile) — the task's tests by eye for these rules. Moving a file between layers (`git mv`) is not caught with `--base` — check by eye. Within a task (`{TASKS}/<key>/` exists) — instead of separate commands `selfcheck.py <project> --task <key> --base <MR base>` (reviewer subagent — also `--no-install`; `self-check.md`, "Running checks"): the same content already checked — the result and the "check by eye" list come from the journal, not repeated. Did not start or crashed — write exactly that; look up the tool's coverage in its config — a diff outside coverage is named as such. CI without gates — the local run is the only gate, result explicitly in the report. An e2e failure without an environment — not a signal, but not green either.
7. **MR hygiene** (an item without its own tag — `mr-hygiene`; items with a tag — that tag; levels — `review-tags.md`):
   - lock file updated together with the manifest (`go.sum`/`composer.lock`), no unused imports or conflict markers; generated files do not slip in as an unrelated change (`mr-hygiene-lockfile-drift`);
   - routes/DTOs changed → Swagger regenerated (slot `architecture` (`rest-api`));
   - a new route without auth middleware — `missing-auth-middleware`: the "intentional?" case and the level — the direction's security catalog (slot `security`), not MR hygiene;
   - MR title and commits — `approaches/process/git.md` («Commits», «MR»: the commit format, one task, type by the main goal) and slot `org.git`;
   - the diff introduces or changes the language, runtime or base image version (`go`/`toolchain` in `go.mod`, `FROM` in Dockerfile, CI image, `php` in `composer.json`) — the version is supported and on the latest patch of its branch (`outdated-runtime`; end of support — `python3 {DF}/tools/deps/eol.py <project>`, slot `deps.eol` of the modules, a snapshot without network);
   - <a id="deps-fresh"></a>dependency freshness — `python3 {DF}/tools/deps/outdated.py <project>` (slot `deps.outdated`; no slot or «not run» — one line in the report, not a finding). A row `sdk` (behind the module's SDK reference) — read the SDK changelog (slot `review.checks` of the SDK module). Security or bug fixes between the versions, for an SDK or any package — [WARNING]; otherwise behind by a major version — [INFO]; patch or minor without such fixes — not a finding (`dependency-outdated`). Do not update in this task: an update is a separate task on the user's «yes» (slot `patterns` (`code-dependencies`), «Updates»);
   - <a id="deps-audit"></a>known vulnerabilities of dependencies — `python3 {DF}/tools/deps/audit.py <project>` (slot `deps.audit`; no slot or «not run» — one line in the report); a reached vulnerability (Go — the code calls it) or one in a changed dependency — `dependency-risk`; the rest — a line in «Beyond the diff».
   - <a id="deps-licenses"></a>licenses of new dependencies — `python3 {DF}/tools/deps/licenses.py <project> --base <MR base>` (slot `deps.licenses`, no network); a finding — `dependency-license-copyleft`, a question to the user; a candidate (no license, a dev package under copyleft) — check by hand;
   - <a id="duplicates"></a>code duplication — `python3 {DF}/tools/scan/scan.py <project> software --base <MR base>` (jscpd, pairs of 30+ lines touching the diff; not installed — one line in the report; the same call runs trivy over the root — offline on a cached database, rows only of changed files: a misconfiguration — by its tag, a vulnerability — as `#deps-audit`; semgrep — only with `--network`, without it a «not run» line; a candidate — check or drop): each candidate — by `core/style.md`: repetition in the domain is not a finding (O-25), infrastructure and format conversion — `infra-logic-duplicated`, `duplicated-handler-skeleton`, `duplicated-format-logic`; otherwise drop it;
   - **an uncommented cron, an enabled flag, a removed `if (false)`** — a deploy risk: the first prod run goes over all accumulated data; a separate MR and `--dry-run` (`deploy-risk-flag-enabled`);
   - refactor/migration with a switch, or a new contract under the old address without a version — `refactor-toggle` (O-19);
   - comments retelling the code and "AI filler" in texts — remove before review (`core/style.md`);
   - the project doc `AGENTS.md` says otherwise than the diff: the diff changes how to run or check, the environment, an area or a trap the doc describes, and the doc is not updated (`project-doc-stale`; `project-doc.md`);
   - a needed scenario (`testing.md#only-needed`) without a test while the project has live tests — a legitimate comment (no unit test — `missing-unit-tests`); project tests do not run — say so, do not propose them as a check (`testing.md`).
8. **Parallel implementations are checked against each other.** Two or more implementations of the same thing (payment gateways, vendors of one integration, consumers of one event, similar admin panels): one scopes by owner, checks the signature, masks a field, rate-limits, caches only success, the other does not — almost always a copy bug, not a decision. A finding — under the broken rule's tag, the description says which implementation it was compared with. A neighboring implementation is not a sample silently (slot `patterns` (`payments`), "A sibling gateway is not a silent template").

A tagged finding's level — **only per the tag catalog** (O-24; new, inherited, no fitting tag — `review-tags.md`, intro; unconfirmed — `security.md#unconfirmed`). [SECURITY] — always CRITICAL; [ERROR] — fix before merge; [WARNING] — desirable; [INFO] — a suggestion. Comment prefixes — slot `org.review`.

## Tags

The "Category"/"Vulnerability" column in the saved report is a **kebab-case pattern tag**, not a layer: recurring errors are counted by it.

Rules:
- kebab-case, 2–5 English words, names the **pattern**, not a file/layer (`service-direct-db-query`, not `Service` and not "direct DB query in SessionService");
- **reuse** a known tag (catalogs — next paragraph) or one already used in this review, if the finding is the same pattern;
- a new tag only if no known one fits — short, concrete, without the MR's details (details — in `Description`).

Tag catalogs with levels — the reviewer reads the shared one and those of its chain: shared — `approaches/process/review-tags.md` (code location, names, errors, impact, MR, style); direction and stack — slot `review.tags` (for a server the direction's catalog — layers, transactions, concurrency, performance, cache, outbox, lists); security — `approaches/process/security.md`, "Security tag catalog", and the direction's catalog (slot `security`; signs — same place, in the stack). Tags in slot `patterns` tables and the steps above are the catalog's. A new tag — same format.

## Report

One format — the file from the "Persistence" section below (tables with tags). In chat — only the summary: file path, verdict, number of findings by level (in the `/jdi` chain — no longer than 15 lines, `subagent.md`). For each finding in the table: id `R<n>` (numbered through the file, a «Round N» goes on from the last id; fix briefs and the next round cite them), file, line, tag, a description with how to fix it (a code fragment — only if it cannot be understood without one); description text — `core/style.md`, "Any text for people": what is wrong and how to fix, no intros or retelling of the code. Text of comments, docblocks, Swagger, error messages in the reviewed code — per the same section, tag `ai-style-text` (comments — `ai-style-comment`).

<a id="concrete-case"></a>An [ERROR] about behaviour (wrong result, lost data, crash, race) names the concrete input or situation and its wrong result (`PATCH … with an empty name → 200, the name erased`); none can be named — not a finding. [SECURITY] — its trace from input to the spot (`security-audit.md#confirm-by-test`); an unclear trace — [WARNING] «not confirmed» (`security.md#unconfirmed`), not dropped. A rule finding (architecture, placement, style) names the broken rule with its anchor instead.

A [SECURITY] finding — column "Confirmation" with a status (`security-audit.md#confirm-by-test`). The reviewer reads code and does not write or run attack tests: «by reading» (the trace from input to the spot is in the description); «confirmed by a test» — only a test already in the diff or the `selfcheck.py` journal; «not confirmed — <reason>» — a D1 reason (a product decision). An unclear trace is not [SECURITY]: [WARNING] per `security.md#unconfirmed`. A «not confirmed» finding keeps its level; its fix starts with the reproducing test (same place, «In a fix»).

The report — most expensive first: security → double charge / lost payment → dead-end status → deploy risk → architecture → style.

Verdict:
- **PASSED** — 0 errors and 0 [SECURITY] findings
- **CHANGES NEEDED** — 1–3 errors, 0 [SECURITY] findings
- **CRITICAL** — at least 1 [SECURITY] finding, OR 4+ errors, OR a forbidden dependency between layers

Verdict, Summary counts, finding ids, tag form and levels, the [SECURITY] «Confirmation» status (a named test exists), rounds ≤ 3 (a round past 3 — only with the user's «Review round N: yes» in `answers.md`), the «State ref» line of the last round 2+ (a commit) — checked at role finish (`tools/guard/result.py`); in a fix review — also the last `prefix` run (`bugfix.md`, «Bug fix review»).

## Document review

A codeless result (the step's files from the brief instead of `git diff`): "Order" items 2–8 and "Beyond the diff" do not apply. Checked, in order: the direction checklist (slot `checklist`) and the result form (slot of the direction's results; its program check — the `selfcheck.py` journal); each requirement R* and criterion AC* of `requirements.md` has its answer in the result — `result-incomplete`; the answers in `answers.md` are followed. The result's text — `ai-style-text` (filler and retelling only, the form stays the module's). Reasoning (conclusions from data, alternatives) — the `critic`'s; review does not repeat it. Tags — slot `review.tags` and "Sources and conclusions" of `review-tags.md`. Report — "Persistence" without "Security" and "Summary by category"; title `{direction} Review`.

## Repeat round

In the `/jdi` chain, round 2+ (the brief has "round N", the previous round's finding ids `R<n>` and the files changed since): the reviewer is a fresh agent, the previous round's rules are not in its context (loading — `skills/jdi-review/SKILL.md`, Step 2, "Repeat round"). Checked: (1) each previous-round finding from `review.md` — closed or not, (2) only code changed since the previous round, by the same rules, (3) changed `threats.md`/`design.md` — by the layer rules ("Order", item 1). The report is appended to the same `review.md` as section "Round N". Before the fix the orchestrator stores the reviewed state as a ref (a commit: `git stash create` for tracked files — on a clean tree it prints nothing, then `HEAD`; new files — their `git hash-object -w` ids listed next to it) and passes it in the brief: round N reads `git diff <ref>` for what changed, not file hashes. The round's section starts with `State ref: <sha>` from the brief; the brief has none — ask the orchestrator, do not guess.

---

## Persistence

The report — `{TASKS}/<key>/review.md` (design review — `review-design.md`, a subtask — `<key>/<sub>/review.md`); deviation log ("Order", item 9) — `{TASKS}/<key>/rules-log.md` of the same folder. The folder — `workdir.task_dir` (`tools/modules/workdir.py`).

- In the `/jdi` chain — the task's key from the brief.
- A direct run — its own task: key `review-<YYYY-MM-DD>[-N]` (today's date; that folder exists — the first free `-2`, `-3`…). A report outside the task folder is not written.

**Type** — the line `Type: <type>` under the title: `all`, `staged`, `diff`, `path`, `module`, `mr-<number>`.

**File format:**

```markdown
# {stack or direction} Review — {type} [{YYYY-MM-DD HH:MM}]

Type: {type}

## Summary

| Parameter       | Value                 |
|-----------------|-----------------------|
| Review type     | {type}                |
| Date            | {datetime}            |
| Files checked   | N                     |
| Vulnerabilities | S                     |
| Errors          | E                     |
| Warnings        | W                     |
| Info            | I                     |
| Verdict         | PASSED / CHANGES NEEDED / CRITICAL |

Also checked (a direct run): what was checked without findings — items, commands and their result.

---

## 🔴 Security (CRITICAL)

| # | File | Line | Vulnerability | Description | Confirmation |
|---|------|------|---------------|-------------|--------------|
| R1 | `path/to/file` | 42 | `sql-injection` | Vulnerability description | by reading / not confirmed — reason / confirmed by a test `file::name` |

---

## Errors

| # | File | Line | Category | Description |
|---|------|------|----------|-------------|
| R2 | `path/to/file` | 42 | `service-direct-db-query` | Problem description |

---

## Warnings

| # | File | Line | Category | Description |
|---|------|------|----------|-------------|
| R3 | `path/to/file` | 10 | `nested-call-chain` | Description |

---

## Info

| # | File | Line | Category | Description |
|---|------|------|----------|-------------|
| R4 | `path/to/file` | 5 | `else-after-return` | Description |

---

## Summary by category

(grouping for the summary; finding rows above carry only tags)

| Category     | Errors | Warnings | Info |
|--------------|--------|----------|------|
| Security     | N      | —        | —    |
| Correctness  | N      | N        | N    |
| Architecture | N      | N        | N    |
| Conventions  | N      | N        | N    |
| Domain       | N      | N        | N    |
| Entrypoint   | N      | N        | N    |
| Infra        | N      | N        | N    |
| Workflow     | N      | N        | N    |
| SDK patterns | N      | N        | N    |
| Bootstrap    | N      | N        | N    |
| Payments / incidents | N | N     | N    |
| Data / list drift | N | N        | N    |
| MR hygiene   | N      | N        | N    |
```

A component review of a system audit (`/jdi-audit`) — one more last column «Fix» in each finding table: how to fix, one line (the audit direction, «Findings»).

After writing, report the report's path (`{TASKS}/<key>/review.md`).

If the review surfaced comments absent from the checklists and tag catalogs — a `review` line in the task's `rules-log.md` (with a quote and the MR number) proposing "framework: a tag in the catalog and a checklist item — core (`approaches/process/review-tags.md`, `core/checklist.md`) or stack (slots `review.tags`, `checklist`)". Decided at the log review: in the `/jdi` chain — at the task's end; a direct run — at its end (`skills/jdi-review/SKILL.md`, Step 4).

---

## Fixes

Only on a direct `/jdi-review` run; not in the `/jdi` chain — there the orchestrator assigns fixes.

After the report ask: "Fix the **[ERRORS]** automatically? I can apply all at once or specific ones — tell me which." On consent — edits via Edit, a short confirmation after each file. <a id="fix-branch"></a>Edits — only on the reviewed branch (`--mr` — the source branch): HEAD is another branch → tree clean — `git switch <branch>`; dirty — stop and ask, do not `stash`. Commit — only on a separate confirmation.

---

## <a id="mr-post"></a>Publishing to the MR

`--mr` without `--no-post`, after the report is saved; nothing goes into the hosting before the user's «yes». Slot `host.reply` (no slot, no CLI or not authorized — the report stays a file, say so).

1. Findings file next to the report (`<report>.json`, fields — slot `host.reply`; a finding's stable id, exceptions and the delta between runs — `tools/findings/findings.py`, the one schema for review, scanners and audits): every finding of the report and every «Not covered by rules» topic (level `QUESTION`); `text` — the report description for the MR author (`core/style.md`, "Any text for people"; no framework, tags or `R<n>` ids — the hosting does not know them); prefix — per slot `org.review` (its level → prefix table; a blocking one carries the rule link it requires; no slot — the class by level: `blocking`, `suggestion`, `question`).
2. Plan — the slot's command without writing: which finding becomes a thread on its diff line, which goes into one general comment (a line outside the diff or no line), which was posted by us before (a repeat run — not posted again). Show it to the user with the texts.
3. «Yes» — the same command with the write (an `ask` stop); a text changed — the plan and the «yes» again. Ids of the new threads — into the report, section «Published». Threads are not resolved, the MR is not approved here.

---

## Security audit

A deep audit of the whole repository — `/jdi-security audit` (`approaches/process/security-audit.md`); `/jdi-review --security-audit` — a synonym. A regular review checks security per slot `security` on every diff.
