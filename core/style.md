# Author's style

How the author writes code in any language, from real code and review comments (MR!93, !99, !103, !151); model — stack reference examples (slot `example`). Language rules — slot `style`, refining this file.

---

## Comments

- A doc comment on every public type, service/repository/workflow method and on entity and model fields — **if it has something to say beyond the name and signature**. A domain entity and a storage model — with a description of the structure; a field — when the meaning is not visible from the name: units, format, a meaningful empty value, a link to another record. Obvious fields (`ID`, `CreatedAt`, `Name`) — none. No description on an entity or non-obvious field — a warning (form — slot `conventions`).
- <a id="class-header"></a>**Class header** — always, in any language: the main class/type of a file has a header — one line on its purpose + the author (name and email); the line says what it does and why, not a retelling of the name; form and exceptions (PHP — every class, an anonymous migration class without the author; Go — the file's main type) — slot `style`, «Class header». PHP: a model has `@property` for every field — always; a field description — for non-obvious ones (slot `style`, `#models`).
- A description that retells the name is redundant (tag `comment-restates-name`, level — in the tag catalog `approaches/process/review-tags.md`): `findAliveByIds` → "Non-deleted buildings by a set of ids", `getUserById` → "Get user by id". Nothing to add — no description; in PHP only `@param`/`@return` stay if they refine the type or shape (`array<int, Building>` — "map building id => building"), otherwise no method docblock.
- <a id="shortcut"></a>A deliberate known limit is marked where it is: `// shortcut: <limit>; upgrade when <trigger>` (`// shortcut: one instance only; upgrade when a second replica appears`); a bare `TODO`/`FIXME` without a trigger is not added. The reviewer treats a marked shortcut as a decision, not a finding, unless the expected load already exceeds its limit.
- Format: `Name Description` (description language — section «Language») — identifier first, then meaning:
  ```go
  // GetTariff Tariff by ID: cache first, on a miss — DB, writing the result back to the cache
  // GraceMinutes Extra time to leave after payment (minutes). 0 = disabled
  ```
- A comment explains **why** or the non-obvious (business rule, DB/external system quirk, bug fix), not retells the code:
  ```go
  // The DB stores timestamp without timezone in Asia/Almaty, Go reads it as UTC.
  // Reassign the location without shifting the value.
  ```
- The meaning of a value not visible from the code is an acceptable comment: `null` for a scope (PHP) — no restriction (in Go "no restriction" is an explicit `{Owner}Scope{All: true}`, the zero value — none), `0` — disabled (like `GraceMinutes` above). Forbidden is retelling code, not explaining a value.
- "AI-style" comments are forbidden: retelling lines ("create the struct", "check the error"), walls of text above a simple function.
- A needed "why" from a long class docblock moves to the method/line it concerns; the class docblock is one line on purpose.
- Code and tests have no references to task artifacts (`design §4.2`, `QA-405`, `R15`, `T3`): a task artifact is not a lasting reference — by default `{TASKS}/` is not committed (`local`: hidden by `.jdi/.gitignore`), and committed (`task_artifacts`, `approaches/process/git.md`, «Commits») it describes a past task — `task-artifact-ref-in-code`.
- **A comment stays only if without it one cannot understand** a business rule, a data/DB/external system quirk or a bug fix — one or two lines. **Not written** (also "AI-style", tag `ai-style-comment`):
  - explaining architecture and responsibility split: "checked here, not in Request", "the dictionary knows nothing about buildings — the link is assembled here", "the only place that knows about legacy";
  - retelling configuration and links between classes: "buildings come from the context (Middleware → Helper)", "api — group: metrics and log";
  - "not A but B" constructs, "writes to X, not Y: the client cannot spoof it";
  - what a type or framework rule already says (a description retelling the name — `comment-restates-name`, see above);
  - on a port (repository interface, notifier, publisher) — who implements it and how, what wires it, and its history: "implemented by the Postgres repository, wired in `module.go`", "used to be an HTTP client". A port comment says **what** the operation does for the consumer.

  Rules and code handle this, not comments; such comments go stale first.
  ```php
  // bad
  // Format (integer > 0) is checked by Request, here — only access
  // building_ids — taken from the request context (Middleware → Helper)

  // good: no comment — or a real "why", or the meaning of a value not visible from the code
  // $buildingIds: null — no restriction by buildings
  // services.dictionary_id without FK: deleting a used item breaks the quantity calculation when paying for an order
  ```
  ```go
  // bad: port comment about wiring and history
  // GetByID Tariff by ID; implementation — postgres/billing/tariff, wired in bootstrap, added instead of the HTTP client

  // good: what the operation does for the consumer
  // GetByID Tariff by ID within the scope; nil, nil — not found
  ```

## Names

- A function, method, type or field name promises exactly what the code does (tag `service-method-name-mismatch`), e.g. a queue or async term (`Enqueue`, `dispatch`, `Schedule*`) on an operation that synchronously writes to the DB or makes a direct call without a queue. Stack naming exceptions — slot `conventions`.
- Names in code, env variables, config keys, log and journal values, README — by meaning, not by process ids (`C1`, `E9`, `AC2`, `Th5`, `T3`, `AQ63`): those ids live only in `{TASKS}/` (tag `task-artifact-ref-in-code`); `CHARGE_CALLBACK_ABANDONED_SECONDS`, not `C1_TIMEOUT_SECONDS`.
- File name = what is declared in it (`repository.go`, `publisher.go`, `dto.go`), not an abstraction (`ports.go`, `types.go`, `utils.go`). Exception by the stack list — interface group files of a Go domain module (`modules.go`, `system.go`, slot `conventions`, `#interface-files`).
- A complex operation's file name — concrete action + type: `calculate_session_debt_workflow.go`, `recalculate_debt_command.go`, not `workflow.go`/`command.go`.
- Abbreviations fully uppercase: `ID`, `URL`, `HTTP`, `DTO`, `JSON`.

## Code form

- Blank line between logical blocks and before `return` (except the first line inside `if`/`for`).
- **Early exit instead of `else`.** An error or edge case check — immediately, with `return`/`throw`/`continue`; the main scenario goes without nesting. No `else`/`else if` after a branch ending with an exit; an `if / else if / else` chain over a value — `switch`/`match` or early exits. `else` stays only where both branches continue and both are short. Tag `else-after-return` (level — tag catalog). For all stacks, incl. Python in UI tests; examples — slot `style` (Go — `#no-else`, PHP — «Code form»).
- More than 3 function arguments → a `Params`/`Input` struct in `dto.go` (tag `too-many-params`). Not counted: `ctx context.Context`, `t *testing.T`, `b *testing.B`, `f *testing.F` (`func assertTariff(t *testing.T, got *Tariff, id uint, name string)` — three arguments). Not for constructors (`NewX`, `__construct`): DI dependencies; many of them signal the object does too much, not a reason for `Params`. Restoring an entity from storage (`Restore*`) is not such a constructor — the state goes in a struct with named fields, not positional values of one type in a row. Nor Go route `SetRoutes`: router, handler and auth middleware come from module assembly (Go: slot `sdk.topics`, topic `entrypoint/http`, "routes.go"). Allowed: up to 3 positional + an options DTO last (`extractEntry($archive, $entry, $dest, ?Options)`). Private steps extracted from a long method — up to ~5 parameters and no by-reference parameters; more, or `&` needed — step state into a small object/DTO.
- A chain of 3+ calls (builder) — one call per line.
- Size is a reason to check whether responsibilities got mixed, not a hard limit: a function/method longer than ~50 lines — `function-too-long` (extract steps into private methods; **except a repository method**: a query is not split into private piece-methods — slot `conventions`, `#query-whole`; a long query is a sign the data should be assembled from several repositories in a service/workflow; **nor a module's linear assembly** — Go `Init` of `module.go`: constructor calls and registrations one after another, only error checks branch; a scenario method is split); a class/file longer than ~500 lines — `class-too-long` (a stack may set its own limit — slot `conventions`, `#file-size`): in review show which responsibilities it splits into, or justify in 1–2 lines why not (one external system/resource, all logic around it); the justification — a line in the class docblock. Splitting long methods may grow the class — the method rule has priority, the class size is then justified. Not counted: tests, getter/setter DTOs, generated code, data dictionaries.
- One file — one responsibility; DTOs, constants, enums, interfaces — in their own files, not in the service file (tag `several-types-in-file`).
- <a id="metrics"></a>**Structure metrics — candidates, not verdicts.** `lint.py` prints a line «candidate — verify» (the run does not fail) for: cyclomatic complexity over 10 (tag `complexity-too-high`), a function/method over 40 lines (`function-too-long`; Python — over 40 statements), more than 4 parameters (`too-many-params`; Python — positional ones, keyword-only up to 7 in total); PHP also — block depth over 3 (`nested-call-chain`), more than 4 `return` (tag `too-many-returns`), a class with more than 10 public methods or 7 constructor dependencies (tag `class-too-wide`), a chain through more than 3 objects (tag `call-chain-too-long`), two types in a file. The reviewer decides by the rules above: a flat `switch`/`match` over values, a repository query, DTO getters are not findings.
- **Repetition in the domain is allowed for path independence** (O-25). In Service, Command/Query and Workflow similar scenarios are written separately even if steps repeat: each status transition is its own Command (slot `architecture` (`entity`), «State transition»), a workflow reads top to bottom without jumps. A shared skeleton (State Machine / Strategy / Template Method) is not extracted in the domain; repetition there is not a finding. Does not apply to format conversions and infrastructure — those are written once (sections below: «Repeated handling — one helper», «Technical mechanics — as a component»).
- **Duplicated handler skeleton** (`duplicated-handler-skeleton`) — only in infrastructure: consumers, transport jobs, adapters. Several handlers almost verbatim repeat one step order (idempotency-check → specific action → log write), differing by 1–2 method calls. How many copies are tolerable and when to extract — section «Technical mechanics — as a component» below; levels — tag catalog. In the finding: all files with the repeated skeleton and a proposed shared skeleton (a function or method with steps `idempotencyCheck → action → writeLog`, `action` — via interface, `match`/`switch`/`map` by type, DI); do not insist on immediate refactoring if it is outside the task's focus. Not a finding: repetition in the domain (item above). Stack signs — Go: slot `conventions`, "Warnings"; PHP: slot `review.checks`, "Duplicated infrastructure handler skeleton".
- **Reads top to bottom — no nested calls or behaviour closures** (tag `nested-call-chain`; e.g. `whereExists($this->service(static fn ($q) => $q->whereNotIn(...)))` and `array_values(array_unique(array_filter(array_map(...))))`).
  1. A closure does not pass behaviour into **your own** method ("add something inside"): the method returns a ready object or value, the caller extends it with a normal call. Exception — library and core APIs where a closure is unavoidable (condition grouping `where(function ($q) { … })`, transaction `run()`, `afterCommit()`, `through()`, `array_map`).
  2. **Sequential, not nested.** A call is not nested in a call: each step — own line and named variable (`$setting = …getByKey($key); $cards = …handle([$setting]); return $cards[0];`, not `…handle([…getByKey($key)])[0]`). An index or method on a call result (`foo(...)[0]`, `foo(...)->bar()`) is the same case. An `array_*` chain — `foreach` or named intermediate variables. One level with a short argument is allowed: one call of a mapper, helper or getter on input data or a ready variable (`handle(toDto(request))`, `NewResult(mapRow(row))`). Unfolded: a call inside an argument (two levels or more), an index or method on a result, a call chain in an argument. Syntax and examples — slot `style`. `->when($cond, fn …)` is a behaviour closure; use `if` instead.
  3. A lambda — one line, one expression, no branching and no `use` of 3+ variables; longer — a named private method or first-class callable (`Mapper::toEntity(...)`).
  4. A closure parameter does not repeat an outer variable name (`$query` inside `$query`); a nested query/element is named by meaning (`$service`, `$subOrder`).
  5. Block depth at most two (`if` inside `foreach`); a third level — early exit, `continue` or a method.
  6. An intermediate variable names the entity (`$aliveService`, `$buildingIds`), not the type (`$q`, `$arr`, `$tmp`).
  7. A fluent chain argument is not another chain: name it first.
  Applies to all code, incl. tests (except data providers and mock descriptions, where PHPUnit sets the form). Examples — PHP: slot `style`, «Code form».

## Repeated handling — one helper

A format conversion or other pure technical operation on primitives — phone, IIN, card number, licence plate normalization, money and date formatting, string parsing, masking, hashing — is written in the project **once** and called from everywhere.

Before writing one, in order:

1. **SDK/core** — slot `sdk.capabilities`: Go — `core/pkg/validation.NormalizePhoneNumber`, `CheckValidPhone`, `CheckValidEmail`; PHP — the SDK's validation helpers (a regex enum with `MOBILE_PHONE`, `EMAIL`…, a regex rule), if the project's SDK has them. Exists — just call it.
2. **Project** — grep helpers (`Core/Helpers/`, `pkg/`) and characteristic fragments (`preg_replace('/\D`, `strings.Map`, `unicode.IsDigit`, `+7`, `substr($phone`). Exists — call it; not in a helper (inline in a Request or service) — extract into a helper as part of your change and call from there; switch the old place to the helper too if it is in the task's files.
3. **Nowhere** — a helper right away, even with a single call.

What counts as a helper (and what it is not):

- **a pure function on primitives**: string/number in, string/number/bool out; no DI, no DB, no configuration, no domain types (entity, DTO, model); deterministic; covered by unit tests for edge cases (empty, `null`, already normalized, garbage);
- **not a business rule**: "phone is mandatory for a legal entity", "discount for tariff X" — that is the domain (service/validator) or workflow, not extracted into a helper (P-11: `Core/` — technical only);
- **not an infrastructure workaround** — for those see section «Technical mechanics — as a component» below;
- **not "a shared service for all domains"** — `Domains/Shared/`, `common` packages with business logic are not created (slot `structure`).

Where it lives and how it is named — slot `structure`: Go — section «Tests» (slot `structure.tests`), line "format conversion helper"; PHP — «Subproject tree», paragraph "Helpers". By layer: input normalization — at the boundary (PHP — a Request's `prepareForValidation()` calling the helper; Go — handler/consumer mapper), further down — the already normalized value; formatting for output — in the Response/mapper with the same helper; no format conversions in the service and repository.

Review: a second copy of a conversion and an inline implementation of what the SDK or a project helper already has (reinvention, like `repository-reinvents-core-helper`) — `duplicated-format-logic`; the level of each case — in the tag catalog (`approaches/process/review-tags.md`, O-24).

## Technical mechanics — as a component

Code solving an environment task, not a domain one, is a shared component from the first place, not lines in every function (O-27). Repetition in the domain is allowed (section «Code form» above, O-25).

- **How to tell** — by the task, not name or list: the code answers "how" about the environment — start, stop, read settings, connect, send, receive, parse, serialize, retry, log, map an error into a response; it takes and returns nothing domain (entity, DTO) — only environment primitives (request and response, broker message, bytes, stream, connection string, environment variables); and it is needed in every place of its kind — every external service call, handler, repository, consumer, entry point. Examples, not a full list: server start and stop, config reading, DB connection, HTTP request to an external service (request with `ctx`, timeout, status → error, body parsing), writing a response and error, pagination parsing, transaction, retries, a consumer or transport job skeleton, a workaround for a third-party library or protocol problem.
- **Single-use mechanics** (server start — one per application) — also a component: the call site (`main`, controller, service client) holds only its own — assembly, endpoint, DTO, request.
- **A ready component exists** (SDK, framework, core, shared project code) — only it; an own implementation, even the first time, is reinvention. Before writing mechanics, search the whole project by the task's sign: implementations are almost always named and written differently; a comment explaining a library or protocol problem rather than a business rule is also a sign.
- **None ready** — the component is written in the project: Go — `pkg/`, PHP — the subproject's `Core/` or a helper (slot `structure`); a domain port implementation (external service client, repository) stays in infrastructure and is built on top of the component — holding only its own. Different packages and domains do not justify a second implementation.
- **No generalization for the future**: the component holds only what its call sites use now; no parameter, mode or interface "just in case" (`core/principles.md`, «Write like the project»).
- **The developer does not edit the SDK and core** (own owner and versions). A domain-free component needed in several services — the task result proposes moving it into a package (SDK, organization core); decision and move — the user's.
- **Legacy**: copies of mechanics the task does not touch are not a task finding; the task adding one more is a finding, and the result proposes merging the copies into a component.

Tags and levels of each case — the catalog (`approaches/process/review-tags.md`): `infra-logic-duplicated`, `duplicated-handler-skeleton`; ready in the SDK or core — `sdk-reimplemented` (Go), `repository-reinvents-core-helper` (PHP). Example and form in the stack — slot `conventions#infra-once`.

## Data between layers

- Between domain and infrastructure — typed values or DTOs. A "DB column → value" map (`map[string]any`, an array with snake_case keys for `update`) is built only in infrastructure (mapper/repository), not in the domain. Partial update — a `Patch` DTO + a mapper in infra.
- Default values (status on creation, etc.) are set by the domain — a model or factory (Go — `New*`), not the Request and not the entry-point mapper (slot `architecture` (`entity`), «State transition»).

## Domain values
<a id="domain-values"></a>

- Domain values — types, statuses, kinds, providers, actions — a named enumeration of their domain or `Common` (slot `architecture` (`modularity`), «Shared business glossary»), not a string literal or separate class constant, in any layer incl. repository and mapper. A value in the enumeration is not repeated by a second constant. Not yet in it — add it first. A value of a closed set that arrives as a string from outside (a connector type `gbt`/`ccs2`, a partner status) — the same: its own type with constants, brought to the canonical form at the boundary (adapter mapper, request parsing); case folding or trimming in the domain (`EqualFold`, `ToLower`) is a sign the value was not normalized at the boundary.
- A subset of values ("states that can be paid") — a function or method of the enumeration itself, not a list of values in another class; one subset — one place. Whether an action is allowed on a specific record is not an enumeration method but an entity/model method that uses the subset (slot `architecture` (`entity`), «State transition»).
- Not a domain value — a plain constant: a setting (number, default value), a technical name (DB index or constraint, DBMS error code, buffer size). Enumeration form and tags — slot `conventions#domain-values`.

## Errors

- Errors are not swallowed: each is handled or propagated up (tag `error-swallowed-silently`).
- <a id="error-reported"></a>**A deliberately non-propagated error goes to the error tracker, not only the log** (tag `error-not-reported`). Not propagated — when there is a fallback and the flow must not stop: the record is saved but resetting the cache, syncing with an external system or queuing a job failed. A log alone is not enough. Exception — healthcheck/readiness probes (called every few seconds): failure cause — to the log, the probe response — generic text without the cause; cause recorded nowhere — still a finding. Console command and cron: failure — to the tracker (slot `architecture` (`service`), «Errors»); a command error is propagated up if the stack's command runner itself sends it to the tracker, and a failure of a batch item after which the command continues is sent by the command itself. Stack form — slot `conventions#error-reported`.
- Technical errors are wrapped with context and identifiers: `fmt.Errorf("sync session event failed (outbox_id=%d, parking_id=%d): %w", ...)`.
- Business errors for the user/client — short, language — section «Language»: `errors.New("активная сессия не найдена")`.

## Language

- Identifiers, technical log messages and error wraps — in English.
- Language of comments, business error messages, Swagger `@Summary`/`@Description` and docs — slot `org.language`. No slot — as in neighbouring code of the same kind; no model — the user's language.

## Any text for people

Everything written for a human, not a compiler: comment and docblock, Swagger `summary`/`description`, commit message and MR description, reply or comment in an MR thread, client error message, finding description in a review report, question to the user, a `rules-log.md` line, `result.md`. Write as a colleague would: **to the point, like a human, no "AI fluff"**. Comments — also «Comments» above.

**What the rule does not cover.** It is about tone and extra words, not content. Artifacts and exchange between roles — `requirements.md`, `design.md`, `plan.md`, `qa.md`, `threats.md`, `review.md`, orchestrator briefs and agent results — follow their templates (`approaches/process/*.md`, `subagent.md`) in full. The no-filler rule below also applies (`core/principles.md#brevity`). All sections, tables, R*/AC*/T*/`design §…` references and details the next role needs stay; removing structure or references "for brevity" is not allowed. The ban on mentioning the framework and artifacts below applies to what leaves the task — code, Swagger, commits, MRs and threads.

- The point in the first sentence. The text ends where the content ends.
- No intros, thanks or wrap-ups: "thanks for the comment", "great question", "you are absolutely right", "hope this is clearer", "to sum up". No promises ("I'll try to take it into account").
- No bureaucratese or intensifiers: "the said", "within the framework of", "is carried out", "a decision was made", "absolutely", "certainly", "indeed", "works correctly". Use verbs: "moved", "removed", "added a check".
- Do not retell code, diff or the obvious; do not explain architecture and layer responsibility in text — rules and code handle that (see «Comments»).
- In code, Swagger, commits, MRs and threads — nothing about the agent and AI as author (`Co-Authored-By: Claude`, "Generated with Claude Code", `@author Claude`, "generated by AI"), the framework, prompts, "project rules in `.claude`" or `{TASKS}/` artifacts (`design §4.2`, `T3`, `R15`). Inside task artifacts these references are mandatory. Go and PHP files are checked by line rules (`grep:ai-attribution`, `grep:comment-restates`, candidates `grep:comment-wall` — the rule table of the stack module).
- Short: a comment — 1–2 lines, a thread reply — 1–3 sentences, a commit message — one line, format and length — slot `org.git`, no slot — as in the repository history, a review finding description — what is wrong and how to fix it. Lists and headings — only when there are several thoughts.
- Reply to the user in chat — `core/principles.md#brevity`, «Chat».
- No emoji. Code — a short fragment in backticks, only if needed to understand.
- Language — section «Language»: identifiers and logs in English, texts for the team and client — slot `org.language`, no slot — as in neighbouring code.
- In review — tag `ai-style-text` (code comments — `ai-style-comment`), level — tag catalog.

Examples — with organization agreements (commit format, language); tone and length are general.

```
commit   bad:   feat: implemented comprehensive tariff debt calculation functionality taking into account all requirements
         good:  feat: add tariff debt calculation

swagger  bad:   This endpoint performs retrieval of the list of tariffs for the specified building taking access rights into account
         good:  Building tariffs. Building — from the request context, deleted ones are not returned

thread   bad:   Thanks for the comment! You are absolutely right, as part of the fix this check has been moved to the service.
         good:  Moved the check from StoreRequest to BuildingService via the repository — 3f9a2c1.

error    bad:   Failed to perform the operation: an active session for the given user was not found in the system
         good:  active session not found
```

## What the author removes in review without discussion

A goroutine "just in case", `nil` instead of a mandatory dependency, a wrapper over a wrapper, business logic in a mapper/repository, a domain that knows about HTTP/DB, multi-write without a transaction, a swallowed error, a second solution to an already solved problem. Details — stack checklist (slot `checklist`) and tag catalog.
