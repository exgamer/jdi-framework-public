# Direction backend tag catalog

Tags of any server stack: layers and code placement, transactions, concurrency, outbox, performance, cache, lists, DB schema. Tags of any development (modules, boundaries, glossary, config, external calls, logs, cache principles, memory and CPU) — catalog `software`, the layer before; level rules (new code, inherited, several levels in a column, checklist marks) and shared tags — core catalog (`approaches/process/review-tags.md`); a finding's level lives only in catalogs (O-24). Language, framework and SDK catalogs (slot `review.tags`) are read after this one. Server security tags — `security.md`, «Security tag catalog».

## Layers and code placement

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `service-direct-db-query` | [ERROR] | Storage query (DB, cache, broker) outside Infrastructure: in a service, Command/Query, workflow, handler, consumer; a query or condition piece built in a service/workflow | `architecture/layers.md`, «Layer rules» |
| `logic-in-model-or-repository` | [ERROR] | Business logic in a model (queries, side effects, mutators with logic) or a repository (status `if`, another service or repository call, a business exception incl. «not found»); state rules of the model's own row — not a finding | `architecture/layers.md`, «Layer rules shared by stacks» |
| `controller-has-logic` | [ERROR] | An entry point (controller, handler) holds logic instead of parse → DTO → service/workflow → response | `checklist.md`, `#thin-entry` |
| `repository-calls-service` | [ERROR] | A repository calls an external service or another repository | `architecture/layers.md`, «Layer rules shared by stacks» |
| `service-transaction-not-via-manager` | [ERROR] | A transaction not via the transaction manager port: a framework's own transaction call (e.g. `DB::transaction()`) outside its implementation, a repository's own `transaction()` | `patterns/transactions.md` |
| `repository-param-unused` | [ERROR] | A parameter of a public repository method does not take part in its query (`unsetDefault(int $id)` without `$id` — `UPDATE` of every row) | `architecture/layers.md`, «Layer rules» |
| `repository-multi-query` | [ERROR] | A public repository method runs more than one query ("lock and delete", "read and save"); a paginator and a batch `upsert` — one query | `architecture/layers.md`, «Layer rules» |
| `query-split-into-pieces` | [WARNING] | A repository query assembled from fragment functions, columns as a constant, a subquery in 4+ methods, a monster query with 3+ subqueries over other tables instead of combining in the service/workflow | `architecture/layers.md`, «Layer rules» |
| `repository-returns-mapped-structure` | [ERROR] | The repository decides by values or transforms data for the consumer (`keyBy`, `map`, building structures) instead of raw data | `architecture/layers.md`, «Layer rules» |
| `repository-cross-domain-access` | [ERROR] | The repository writes to another domain's table, calls its repository or carries its logic; a read-only subquery with a comment naming the table owner is not a finding | `architecture/cross-domain.md` |
| `service-thin-wrapper` | [WARNING] | A wrapper method over one check or call (`*OrFail`, `assertValid`, internal `getById` → own repository); a public `findById` for the entrypoint is not a finding | `architecture/layers.md`, «Layer rules» |
| `domain-cross-domain-access` | [ERROR] | A domain Service, Command/Query reaches another domain (model, repository, service, own interface onto its service) — the scenario belongs in a workflow | `architecture/layers.md`, «Dependencies» (O-7) |
| `file-named-by-abstraction` | [WARNING] | File of shared declarations named by an abstraction (`types.go`, `utils.go`, `Helpers.php`…), not by meaning | `core/style.md`, «Names» |
| `missing-blank-before-return` | [WARNING] | No blank line before `return`/`continue`/`break`, except the first line of a block | `core/style.md`, «Code form» |
| `workflow-calls-workflow` | [ERROR] | A workflow calls another workflow (via constructor, `app()`, `new`) or depends on it, incl. through a helper class of its folder (`Support/`, assembler); shared logic — into domain services/Command/Query | `architecture/layers.md`, «Dependencies» |
| `workflow-duplicates-domain-port` | [WARNING] | A workflow declares its own external system port though the domain already has one; a workflow port with a second consumer — into the domain | `architecture/layers.md`, «Dependencies» |
| `workflow-trusts-transport-request` | [WARNING] | A workflow or Command does not check input values (DTO validator) and state rules (model), relying on Request/binding (breaks from console and queue) | `architecture/layers.md`, «Measures by layer» (O-18) |
| `invariants-inline` | [WARNING] | A DTO value check or state/transition rule inline in Service, Command, Workflow instead of `{E}DtoValidator` / `{entity}_validator.go` or a model method (`CanArchive()`) | `architecture/entity.md` (O-26); PHP — slot `conventions`, `#dto-validator` |
| `status-in-update-request` | [ERROR] | A state flag in an update Request or binding (PUT/PATCH); a generic "change status" with the status as a parameter instead of a transition | `architecture/entity.md`, «State transition» (O-28); `architecture/rest-api.md`, «Methods» |
| `enum-contains-business-logic` | [ERROR] | A business decision or legacy classifier predicate in an enum instead of labels and value subsets | `checklist.md#enum-values-only`; PHP — slot `conventions`, `#domain-enum` |
| `stored-value-not-validated` | [ERROR] | A value applied later to traffic is not validated on write (422) | `architecture/rest-api.md`, «Input validation»; `checklist.md#validate-on-write` |
| `scope-param-defaults-unrestricted` | [ERROR] | Owner scope with an "unrestricted" default (`= null`, `nil`, a filter field without a setter, an optional key). Reachable by client input — [SECURITY] `tenant-scope-missing`; without input — this tag with its level | `architecture/layers.md`, «Measures by layer»; slot `conventions`: Go — `#scope-type`, PHP — `#access-middleware` |
| `request-queries-db` | [ERROR] | Input validation hits storage (`exists:`/`unique:`, own rules with a model/repository, a query in validation hooks) — in code and in measures of `threats.md`/`design.md` | `architecture/layers.md`, «Measures by layer» (P-17), «Input validation does not hit storage» |
| `request-business-rule-in-validation` | [ERROR] | A business rule (not a set of allowed values) is checked in input validation instead of the service | `architecture/rest-api.md`, «Input validation»; `architecture/layers.md`, «Measures by layer» |
| `request-missing-bounds` | [ERROR] | A number, string or array in input without an upper bound (DoS via the request body); `id` without `> 0` | `architecture/rest-api.md`, «Input validation» |
| `request-body-not-strict` | [ERROR] / [WARNING] | A route with a body accepts non-JSON or parses the body non-strictly (trailing data, a second object, a repeated key); an existing 422 instead of 413 for an over-limit body — [WARNING] | `architecture/layers.md`, «Record ownership by scope — two cases»; Go — slot `structure`, «Entrypoint Layer» |
| `missing-body-limit` | [ERROR] | The request body is read without a size limit (middleware, handler, `io.ReadAll(r.Body)`); over the limit — 413 | `architecture/layers.md`, «Record ownership by scope — two cases»; `architecture/rest-api.md`, «Statuses» |
| `url-not-by-scheme` | [WARNING] | A new endpoint path not per the organization's URL scheme, without the slot — unlike the project's routes; an existing path — "inherited"; service probes and metrics of context `system` — not this | `architecture/rest-api.md`, «URL»; slot `org.api` |
| `swagger-status-mismatch` | [WARNING] | The endpoint's Swagger does not match what it returns: a missing code (incl. from middleware) or an extra one; an endpoint with no Swagger at all — PHP `controller-missing-swagger`, Go SDK `handler-missing-swagger` | `architecture/rest-api.md`, «Statuses»; Go — slot `sdk.topics`, topic `entrypoint/http`; PHP — slot `conventions`, `#swagger` |
| `request-access-check` | [ERROR] | Access check (user's building, organization) in input validation instead of middleware | `architecture/layers.md`, «Validation, access and data filter» |
| `access-check-outside-middleware` | [ERROR] | Role, permission or access context checked in a controller, handler or domain, not in route middleware; re-checking the owner id in a Go create handler (`architecture/layers.md`, «Record ownership by scope — two cases», case 1) is not a finding | `architecture/layers.md`, «Roles and permissions for an operation» |
| `adapter-config-via-global` | [ERROR] | An adapter's client or config is taken globally inside a method (`app()`/`config()`, creating a client in the repository) instead of constructor injection | `architecture/integrations.md` |
| `http-status-misused` | [ERROR] / [WARNING] | Status or method against HTTP semantics (error as 2xx, 5xx for a client error, GET changes state) — [ERROR]; a code not by meaning, a non-JSON error body — [WARNING]; an existing code in an untouched place — not a diff finding | `architecture/rest-api.md`, «HTTP semantics» |
| `service-baseline-missing` | [WARNING] | A mandatory service element is missing in a new service, or the task removed or broke it | `architecture/service.md`; slot `org.service` |
| `workflow-single-domain` | [WARNING] | A single-domain operation moved to a workflow (incl. a one-domain read result or card assembly; domains counted with the workflow's helper classes) — it belongs in the domain's service/Command/Query; the analyzer gives a candidate, the reviewer confirms | `architecture/layers.md`, «Dependencies» |
| `hidden-async-in-service` | [ERROR] | A hidden goroutine/`dispatch` inside a service when async is not its contract: the caller decides on async (workflow, entrypoint, runner) | `patterns/async.md`; form in the stack — `conventions#async` |

## Transactions, concurrency, outbox

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `multi-write-without-transaction` | [ERROR] | More than one modifying query in a scenario (workflow, service, Command) without a common transaction | `patterns/transactions.md` (O-8) |
| `needless-transaction` | [WARNING] | Own transaction around one modifying query without a lock per `patterns/concurrency.md` (decision O-8) | `patterns/transactions.md` (O-8) |
| `long-transaction` | [ERROR] | External HTTP, publishing, files, `sleep` inside a transaction | `patterns/transactions.md`; `patterns/performance.md` |
| `service-side-effect-timing-wrong` | [ERROR] | A side effect (queue, HTTP, files, cache reset) inside a transaction or before the write instead of after commit | `patterns/transactions.md` |
| `race-on-related-state` | [ERROR] | A related record's state is checked but the race between check and write is not closed: no `FOR SHARE` in the transaction and no accepted risk with the user's answer | `patterns/concurrency.md`, «Race condition — solutions» |
| `race-risk-accepted-silently` | [ERROR] | A race risk accepted without the user's answer (an "accepted risk" comment, no question in «Open questions» of `design.md`) | `patterns/concurrency.md`, «Risk acceptance» |
| `race-on-counter` | [ERROR] | Counter/limit as "read — check — write" instead of an atomic conditional `UPDATE` | `patterns/concurrency.md` |
| `race-on-uniqueness` | [ERROR] | Uniqueness only by a check in code, without a unique index and handling its violation | `patterns/concurrency.md` |
| `race-on-status` | [ERROR] | Status change without a condition on the current status and without a lock; a final status is overwritten | `patterns/concurrency.md`; `patterns/payments.md` |
| `missing-idempotency` | [ERROR] | Redelivery or a callback creates a second record: no idempotency key with a unique index | `patterns/idempotency.md`; `patterns/concurrency.md`; `patterns/payments.md` |
| `lock-order-inconsistent` | [WARNING] | Two scenarios lock the same rows in different order (original then parent vs both by ascending id) — concurrent transactions deadlock (Postgres 40P01 → 500) | `patterns/concurrency.md` |
| `lost-update` | [ERROR] | Concurrent editing marked in «Concurrency» of `design.md` without optimistic locking | `patterns/concurrency.md` |
| `double-processing` | [ERROR] | Several workers on one queue of records without `FOR UPDATE SKIP LOCKED` / a "processing" status | `patterns/concurrency.md` |
| `cron-overlap` | [ERROR] | Cron on several instances without a run lock | `patterns/concurrency.md` |
| `unsafe-distributed-lock` | [ERROR] | A distributed lock without a unique token, TTL or release by own token | `patterns/concurrency.md` |
| `in-process-lock-for-distributed` | [ERROR] | An in-process lock (mutex) as protection against races between requests/instances | `patterns/concurrency.md` |
| `in-memory-state-not-shared` | [ERROR] | A cache, deduplicator, counter in process memory (breaks with 2+ instances) | `patterns/performance.md`, «Memory and CPU»; `patterns/concurrency.md` |
| `cache-stampede` | [WARNING] | A hot cache key without protection from simultaneous refill | `patterns/concurrency.md` |
| `side-effect-without-outbox` | [ERROR] | A side effect needing guaranteed delivery (payment path — always) — fire-and-forget after the write instead of outbox | `patterns/outbox.md`; `patterns/payments.md` |
| `consumer-registration-skipped` | [ERROR] | Broker unavailable at startup — the queue handler is silently not registered instead of reconnecting or failing the start | `checklist.md#consumer`; `patterns/async.md` |
| `payment-without-parent` | [ERROR] | A payment without a related entity (`0` or empty parent record id) is not cut off before the write | `patterns/payments.md` |

## Performance, cache, lists

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `n-plus-one-query` | [ERROR] | A DB query in a loop instead of a batch by a set of ids | `patterns/performance.md`, «Database» |
| `missing-index` | [ERROR] | No index for a filter, sort, JOIN, foreign key, uniqueness in the same migration; the index is also missing in «DB schema» — the same finding, with a note to the design | `patterns/performance.md`; `patterns/migrations.md` |
| `query-without-timeout` | [ERROR] | A DB/Redis query without a timeout (stack mechanism) | `patterns/performance.md`, «Database» |
| `bulk-operation-not-chunked` | [ERROR] | A bulk operation or large selection not in batches (`chunk`/`cursor`/batch, `upsert`) | `patterns/performance.md`, «Database» |
| `heavy-sync-in-request` | [ERROR] | Heavy work (export, mailing, recalculation) synchronously in an HTTP request | `patterns/performance.md`, «External calls and async» |
| `consumer-unbounded` | [WARNING] | A consumer without `prefetch`/worker count set by load | `patterns/performance.md`; `patterns/async.md` |
| `query-not-explained` | [WARNING] | A new heavy query not checked with `EXPLAIN` on realistic data | `patterns/performance.md`, «Database» |
| `expensive-count` | [WARNING] | `COUNT(*)` over a large table on every list request without a deliberate decision | `patterns/performance.md`, «Database» |
| `deep-offset-pagination` | [WARNING] | Deep `OFFSET` on a frequent endpoint instead of keyset | `patterns/performance.md`, «Database» |
| `pagination-format` | [ERROR] | A list's `pagination` block not in the organization's pagination format (slot `org.api`, «Response format»), without the slot — unlike the project's existing responses (own keys, framework format) | `architecture/rest-api.md`, «Response format»; slot `org.api` |
| `list-without-default-sort` | [WARNING] | A list without an explicit stable default sort (key or date + `id`) | `architecture/rest-api.md`, «Input validation» |
| `list-params-contract` | [WARNING] / [ERROR] | List parameters not per contract (defaults, `page` bounds, sort not an enum) — [WARNING]; `page` 0 or missing not converted to 1 before the offset computation — [ERROR] | `architecture/rest-api.md`, «Input validation» |
| `list-filters-conflict` | [WARNING] | Two list filters on one column: the derived default overrides the explicit one, a contradictory pair does not yield 422, or the combination rule is not described in Swagger | `architecture/rest-api.md`, «Input validation» |
| `unbounded-metric-labels` | [WARNING] | A metric label from raw input, the DB or another unbounded set (id, path with ids, email, error text) instead of an enum — series without bound | `architecture/service.md`, «Metrics» |
| `request-filter-not-applied` | [WARNING] | A list request field is validated but not put into the filter or not applied as a condition (and vice versa) | `architecture/rest-api.md`, «Input validation» |

## Impact, migrations, legacy, MR

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `foreign-key-implicit` | [ERROR] | A new foreign key without explicit `ON DELETE`/`ON UPDATE` behavior | `patterns/migrations.md`; `checklist.md#migration-safe` |
| `migration-run-at-startup` | [ERROR] | Migrations or schema creation run by the application at startup instead of a separate command | `patterns/migrations.md` |
| `schema-not-approved` | [ERROR] / [WARNING] | A DB structure change is not in «DB schema» of `design.md` or not approved; review without `design.md` — [WARNING] "check schema approval" | `patterns/migrations.md`, «DB schema»; slot `org.approval`; `approaches/process/review.md`, «Beyond the diff», item 4a |

## Style and text

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `duplicated-handler-skeleton` | [ERROR] / [WARNING] / [INFO] | An infrastructure handler skeleton is repeated: a shared skeleton exists — [ERROR]; the diff adds a second copy or more — [WARNING] "extract into a shared skeleton"; a single handler with an inline skeleton — [INFO]; copies outside the diff are not a finding (a proposal in the result); repetition in Service, Command/Query, Workflow is not a finding (O-25) | `core/style.md`, «Code form»; `core/style.md`, «Technical mechanics — as a component» |
