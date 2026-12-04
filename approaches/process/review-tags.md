# Core finding tag catalog

A tagged finding's level is **only here** (O-24): rule files and checklists carry the tag without a level. Naming a tag and adding a new one — `review.md`, "Tags".

- **New code** (written or rewritten by the task) — level from the "Level" column. **Inherited** (existed before the task, not in the diff) — **[WARNING]** "inherited" (`review.md`, "Order", item 3a); security — always per the security catalog.
- Several levels in the column — by the case named in "Essence"; other cases — the first level.
- Checklist marks (slot `checklist`): **E** — [ERROR], **W** — [WARNING], **I** — [INFO]; on divergence the catalog wins.
- Direction and stack additions — slot `review.tags`, assembly `layers` (`core/contract.md`): catalogs of all modules in the chain, the direction first, then language, framework, SDK (Go server: `backend` → `go` → `gosdk-github`; PHP: `backend` → `php` → `laravel` → an SDK module; the organization module — last); a tag is defined in exactly one catalog; for a server, layers, transactions, concurrency, performance, cache, lists — the direction's catalog. Security tags and their levels — `security.md`, "Security tag catalog", and the direction's catalog (slot `security`).
- A rule without a tag has no level (O-24): add a tag here or in a stack catalog, the rule carries it. No tag fits a finding — a new tag per `review.md`, "Tags", level — by the broken rule, a line in `rules-log.md` proposing "framework: tag catalog".

## Code location, names, errors

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `file-wrong-location` | [ERROR] | File not at its path, not under its name or not in its layer's contents (slot `structure`), incl. when `design.md` or `threats.md` say so; an auxiliary file or a file of unclear type — not a finding (`review.md`, "Order", item 1) | slot `structure`; Go — slot `review.checks`, "File location check"; `approaches/process/review.md`, "Order", item 1 |
| `write-array-instead-of-dto` | [ERROR] | Write data between layers as an array/map of columns instead of a DTO or typed arguments (PHP `validated()` into a service, Go `map[string]any` with columns in the domain) | `core/style.md`, "Data between layers"; PHP — slot `conventions`, `#write-dto` |
| `service-method-name-mismatch` | [ERROR] | A function, method, type or field name promises something other than what the code does (`Enqueue`/`dispatch` without a queue, `update()` with select + create + restore) | `core/style.md`, "Names"; `core/checklist.md#name-is-behavior`; Go — slot `conventions`, `#name-behavior` |
| ~~`service-status-branching-duplicated`~~ | — | not used (O-25, O-26): repeated steps in Service/Command/Workflow — not a finding; a status-validity condition outside the model — `invariants-inline` | — |
| `error-swallowed-silently` | [ERROR] | Error lost: `_ =` for an error, empty `catch`, `catch` with `return null`/default without rethrow, without an exception with context and without sending to the tracker | `core/style.md`, "Errors"; slot `conventions`: Go — `#error-not-dropped`, PHP — `#error-reported`; PHP — slot `checklist`, `#errors-tracked` |
| `error-not-reported` | [WARNING] | A deliberately not propagated error goes only to the log, not to the tracker | `core/style.md`, "Errors"; slot `conventions`, `#error-reported` |
| `console-failure-not-reported` | [ERROR] | A console command or cron failure goes only to its output (PHP `$this->error()`), not to the error tracker (Go `errorreporter`, PHP `ExceptionHandler::report()`) | slot `architecture` (`service`), "Errors"; PHP — slot `checklist`, `#errors-tracked`; Go — slot `checklist`, `#console-failure`; both — slot `conventions`, `#error-reported` |
| `stdlib-reimplemented` | [WARNING] | Own code for what the language's standard library, the platform or an installed dependency already does (a date picker over `<input type="date">`, a loop over `slices.Contains`, a hand-written debounce next to the installed one) | `core/principles.md#reuse-order` |
| `speculative-generality` | [WARNING] / [INFO] | Generality nobody uses: a parameter, option or config key nobody passes or reads — [WARNING]; an interface with one implementation without a layer boundary, external system or substitution in tests — [INFO] (Go — gocheck candidate) | `core/principles.md`, "Simplicity" |
| `unverified-workaround` | [WARNING] | Working around core/SDK/library behavior on an unverified assumption; a PHP special case — `dto-setter-widened-type` | `core/principles.md`, "Honest result" |
| `logic-error` | [ERROR] | The code does not do what its contract or requirement says: a wrong condition or branch, a boundary off by one, a wrong value | `approaches/process/review.md`, "Order", item 1a |
| `tests-failing` | [ERROR] | A task test or a test the diff touches fails or does not compile | `approaches/process/review.md`, "Order", item 1a |
| `api-not-in-version` | [ERROR] | Calling an SDK/core class, method or option absent in the project's version (slots `sdk.capabilities`, `sdk.reference` of the version) | `approaches/process/review.md`, "Order", item 7 |

## Impact, migrations, legacy, MR

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `status-without-consumer` | [ERROR] | A new status/value without a consumer (cron, consumer, transition, manual handling with a described query/alert) — a dead end | `approaches/process/impact-analysis.md`; slot `patterns` (`outbox`), "Form" |
| `dead-code-left` | [WARNING] | The task replaced or removed a usage and left the now-unused method, type, constant or file | `core/checklist.md#dead-code` |
| `impact-unhandled-usage` | [ERROR] | A changed symbol, route, event, table or enum with a usage not accounted for (not in `design.md` "Impact", not changed) | `approaches/process/impact-analysis.md`; `review.md`, "Order", item 8 |
| `contract-change-unasked` | [ERROR] / [WARNING] | A contract changed (API, event, table or cache format for others) without the user's compatibility answer in `design.md` "Contracts"; review without `design.md` — [WARNING] "check whether the contract change was approved" | `approaches/process/impact-analysis.md`, "Backward compatibility" (O-29); `review.md`, "Order", item 8 |
| `enum-list-drift` | [ERROR] | A new enum/status/allowlist value not reflected in all places of the old set (validations, Swagger `enum`, frontend dictionaries, mappers, `switch`/`match`) | `approaches/process/impact-analysis.md`; `review.md`, "Beyond the diff", item 3 |
| `legacy-pattern-copied` | [ERROR] | Implementation carried over from legacy or neighboring code against a stack rule — in code or in `threats.md`/`design.md` measures | `approaches/process/legacy-refactor.md` (O-17) |
| `refactor-toggle` | [ERROR] | Refactor/migration with a switch between old and new implementation, or a new contract under the old address without a version | `approaches/process/legacy-refactor.md` (O-19) |
| `legacy-diff-unrecorded` | [WARNING] | Refactor/migration: behaviour differs from legacy in data, responses or visible behaviour, and `legacy-diff.md` has no row for it | `approaches/process/legacy-refactor.md#legacy-defects` |
| `deploy-risk-flag-enabled` | [ERROR] | An uncommented cron, an enabled flag, a removed `if (false)` — first run on accumulated data | `review.md`, "Beyond the diff", item 7 |
| `mr-hygiene-lockfile-drift` | [WARNING] | Lock file not updated together with the manifest, generated files got into the MR | `review.md`, "Beyond the diff", item 7 |
| `project-doc-stale` | [WARNING] | The project doc `AGENTS.md` contradicts the diff: run, check, environment, an area or a trap changed, the doc not updated | `review.md`, "Beyond the diff", item 7 |
| `outdated-runtime` | [WARNING] | The diff introduces or changes the language, runtime or base image version to an unsupported one or not the latest patch of the branch; an audit — the current version out of support or ending within 180 days (`tools/deps/eol.py`) | `review.md`, "Beyond the diff", item 7 |
| `dependency-outdated` | [WARNING] / [INFO] | A direct dependency (an SDK or any package) behind a version with security or bug fixes — [WARNING]; otherwise behind by a major version — [INFO] | `review.md#deps-fresh` |
| `mr-hygiene` | [WARNING] | An MR hygiene item without its own tag | `review.md`, "Beyond the diff", item 7 |
| `missing-unit-tests` | [ERROR] | A needed scenario (`testing.md#only-needed`) without a unit test while the project has live tests | `core/checklist.md#unit-tests`; `approaches/process/testing.md#only-needed` |
| `test-redundant` | [INFO] | A redundant test: for pass-through, a getter or constructor without logic, for framework, library, ORM behavior, the same case with different data and no new branch | `approaches/process/testing.md#only-needed` |
| `test-fixed-sleep` | [WARNING] | A test waits with a fixed pause (`time.Sleep`, `Thread.sleep`, `waitForTimeout`, a `setTimeout` promise) instead of a condition with a limit — slow and flaky | `approaches/process/testing.md`, "Data" |
| `test-config-untracked` | [WARNING] | The test runner config or the test environment it needs is not in the repository (ignored, no committed default) — a clean clone and CI do not run the same suite | `approaches/process/testing.md#test-config-tracked` |
| `test-name-not-by-rule` | [INFO] | A test named after the method or type (`TestHandler_View`, `test_store`), not the rule or scenario it checks | `approaches/process/testing.md`, «Rules» |
| `test-weak-assertion` | [WARNING] | A test assertion passes under any behavior: a bound the empty result meets, a fact the test wrote itself, only "no error" or "method was called" | `approaches/process/testing.md#strong-assertion` |
| `test-global-state-leak` | [INFO] | A test changes process-global state (a package variable, an SDK registry, env, the default logger) without restoring it — fails when run twice or in another order | `approaches/process/testing.md#isolated` |
| `shared-test-resource-exhaustion` | [WARNING] | Test parallelism over a shared test resource: `-p` × parallel stages × connections per package above the server limit (`max_connections`), parallelism set in several places with different numbers, the test binary `-timeout` at or over the check part limit | the stack's test layout (slot `structure.tests`; Go — «integration-parallel») |
| `debug-output-left` | [ERROR] | Debug output in code: PHP — `dd()`, `dump()`, `var_dump()`, `ray()`, `->dd()`/`->dump()` on a collection or query; Go — `fmt.Print*`, `println`/`print` instead of the logger | slot `checklist`: PHP — `#debug-output`, Go — `#no-print` (`forbidigo`) |
| `design-not-matching-code` | [INFO] | Code diverges from the task's `design.md` (names, file set, behavior, contract) without a deviation line in `rules-log.md`; DB schema — `schema-not-approved` | `approaches/process/review.md`, "Order", item 1 |
| `bugfix-no-failing-test` | [ERROR] | A bug fix without a bug test, or the test did not fail on the code before the fix (check on the pre-fix copy — "passes"), or it checks the fix's implementation, not the behavior from the symptom | `approaches/process/bugfix.md`, "Bug fix review" |
| `bugfix-symptom-patched` | [ERROR] | A bug fix closes the symptom with a check or workaround in calling code, while the wrong place (the cause) remains | `approaches/process/bugfix.md`, "Steps", item 5 |
| `scope-creep` | [WARNING] | Edits in the diff the task does not require; in a bug fix — everything outside the cause and the same defect nearby | `core/principles.md`, "Scope"; bug fix — `approaches/process/bugfix.md`, "Steps", item 5 |
| `bugfix-damaged-data-unaddressed` | [WARNING] | A bug fix without analysis of the data the bug managed to write: no "Corrupted data" in `bug.md`, or a write location missed | `approaches/process/bugfix.md`, "Steps", item 7 |
| `check-silenced` | [WARNING] | A check silencer new in the diff (analyzer suppression, skipped test, coverage exclusion, weakened analyzer config) without a reason next to it | `core/principles.md`, "Honest result" |

## Style and text

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `duplicated-format-logic` | [ERROR] / [WARNING] / [INFO] | Inline format conversion: exists in the SDK/core or a project helper — [ERROR]; a second copy without a helper — [WARNING]; one occurrence, no helper — [INFO] "add one" | `core/style.md`, "Repeated handling — one helper" |
| `nested-call-chain` | [WARNING] | A call nested in a call deeper than one level, index/method on a call result in place, behavior closure, long lambda, shadowing of meaningful names, block depth > 2 | `core/style.md`, "Code form" |
| `else-after-return` | [INFO] | `else` after a branch that exits, nested `if` instead of an early exit, an `if/else if` chain over a value | `core/style.md`, "Code form" |
| `too-many-params` | [WARNING] | More than 3 arguments of a function or method instead of a parameters DTO (exceptions — in the source) | `core/style.md`, "Code form" |
| `comment-restates-name` | [WARNING] | A method/class/field description retells the name | `core/style.md`, "Comments" |
| `ai-style-comment` | [WARNING] | A comment retelling the code, explaining the layer structure and links, an "AI-ish" wall of text; on a port — who implements it and how, history instead of what it does | `core/style.md`, "Comments" |
| `ai-style-text` | [WARNING] | "AI filler" in text for people outside comments: Swagger, client errors, commit, MR, thread reply; in a codeless review — the direction's result text (filler and retelling only) | `core/style.md`, "Any text for people"; `core/principles.md#brevity` |
| `comment-outdated` | [WARNING] | A comment contradicts the code after the change: it describes the old behavior, value, name or branch | `core/checklist.md#comments-text` |
| `task-artifact-ref-in-code` | [WARNING] | A reference to a task artifact in code or tests (`design §4.2`, `QA-405`, `R15`, `T3`): a task artifact is not a lasting reference | `core/style.md`, "Comments" |
| `ai-attribution` | [ERROR] | Claude/AI as author or co-author, a generation mark in code, comments, README, commit, MR (`@author Claude`, «Generated with Claude Code», `Co-Authored-By: Claude`) | `core/principles.md`, "Git"; `core/style.md`, "Any text for people" |
| `function-too-long` | [INFO] | Function/method longer than ~50 lines — extract steps into private methods; not for a repository method (a query is not split) | `core/style.md`, "Code form" |
| `class-too-long` | [WARNING] | Class/file longer than ~500 lines (or the stack's limit, slot `conventions`, `#file-size`) without a shown split of responsibilities or a 1–2 line justification | `core/style.md`, "Code form" |
| `complexity-too-high` | [INFO] | Function/method cyclomatic complexity over 10 — steps or early exits; a flat `switch`/`match` over values is not a finding | `core/style.md`, "Code form" |
| `too-many-returns` | [INFO] | More than 4 `return` in a method — whether it mixes cases | `core/style.md`, "Code form" |
| `class-too-wide` | [INFO] | Class with more than 10 public methods (not a DTO) or more than 7 constructor dependencies — whether responsibilities got mixed | `core/style.md`, "Code form" |
| `several-types-in-file` | [WARNING] | Two or more named classes, interfaces, enums or traits in one file | `core/style.md`, "Code form" |
| `call-chain-too-long` | [INFO] | A call chain reaching through more than 3 different objects (Law of Demeter); a fluent builder is one object | `core/style.md`, "Code form" |
| `infra-logic-duplicated` | [ERROR] / [WARNING] / [INFO] | Technical mechanics at the call site rather than as a shared component: a project component exists — [ERROR]; none ready, and the diff repeats it in two or more places of its kind (or next to a copy) — [WARNING] "extract into a component"; one place — [INFO]; copies outside the diff — not a finding. Exists in the SDK/core — `sdk-reimplemented` (Go) / `repository-reinvents-core-helper` (PHP); a middleware chain in Go `routes.go` — not a finding | `core/style.md`, "Technical mechanics — as a component" (O-27); Go — slot `conventions`, `#infra-once` |

## Sources and conclusions

Results without code (roles `factcheck`, `critic`).

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `source-missing` | [ERROR] | A fact without a source or data date, the source is not a source | `sources.md`, `#what`, `#cite` |
| `source-mismatch` | [ERROR] | A number, quote or period does not match the source | `sources.md`, `#cite` |
| `source-stale` | [WARNING] | Data older than the task's data age without a "stale" mark | `sources.md`, `#fresh` |
| `source-conflict-of-interest` | [WARNING] | An interested source not marked, or a conclusion resting only on it without lowered confidence | `sources.md`, `#interest` |
| `assumption-hidden` | [ERROR] | An unchecked, estimated or inexact claim in the body, not in the section «Unverified and inexact»: an estimate passed off as fact, a mark in a body line, a conclusion or a problem table row resting on an item of the section | `core/principles.md#checked-only`; `sources.md`, `#none` |
| `conclusion-unsupported` | [ERROR] | A conclusion does not follow from the result's data or is stronger than it | `skills/jdi-critic/SKILL.md`, Step 2 |
| `result-contradiction` | [ERROR] | Parts of the result contradict each other | `skills/jdi-critic/SKILL.md`, Step 2 |
| `alternative-ignored` | [WARNING] | An obvious other explanation of the data is not named | `skills/jdi-critic/SKILL.md`, Step 2 |
| `source-weak` | [WARNING] | A key fact rests on a weak source (PR, blog, aggregator, a page with no author) when a stronger one exists | `sources.md`, `#sift` |
| `number-incomparable` | [ERROR] | Numbers compared or summed across different units, currencies, years, bases, periods or definitions | `sources.md`, `#numbers` |
| `causal-claim-unsupported` | [ERROR] | A cause claimed from a correlation, one period or a selected sample | `skills/jdi-critic/SKILL.md`, Step 2 |
| `confidence-unstated` | [WARNING] | A key conclusion without its confidence and reason, or worded more certain than its data | `skills/jdi-critic/SKILL.md`, Step 2 |
| `recommendation-not-actionable` | [WARNING] | A recommendation without who does what, by when and how success is measured | `skills/jdi-critic/SKILL.md`, Step 2 |
| `source-disagreement-hidden` | [WARNING] | Sources disagree and the result gives one number without the reason or the disagreement | `sources.md`, `#disagree` |
| `result-note` | [INFO] | A remark without a broken rule: unclear wording, a check worth doing | `skills/jdi-critic/SKILL.md`, Step 3 |
| `result-incomplete` | [WARNING] | A question or requirements criterion without an answer and without "no data" | `skills/jdi-critic/SKILL.md`, Step 2 |
