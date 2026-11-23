# Layers

Same for any backend stack; in code — the stack's slot `structure` (Go + Go SDK, Laravel and SDK modules). A tag's finding level — in the tag catalog (`approaches/process/review-tags.md`; O-24); rules here give the tag without level.

---

## Five layers

| Layer | Responsible for | Knows nothing about |
|---|---|---|
| **Domain** | business rules of one domain: entity/DTO, repository interface, service, Command/Query | HTTP, DB, queues, other contexts, other domains |
| **Workflow** *(optional)* | aggregate logic across domains | HTTP, transport, DB details |
| **Entrypoint** | input from outside: HTTP per context (admin/client/mobile/integration), consumers, console, cron | business rules, storage |
| **Infrastructure** | repository implementations: Postgres, Redis, HTTP clients of external services, broker | business decisions |
| **Common** *(shared business glossary)* | values and concepts needed by two or more domains: enums, value objects, pure functions over them — no dependencies, I/O or DI | all other layers |
| **Bootstrap / App** | composition: DI, registering modules, routes, consumers | — |

## Dependency direction

```
Entrypoint     → Workflow, Domain
Workflow       → Domain
Infrastructure → Domain          (implements domain interfaces; an external system port — also workflow: Go — implicitly, no import; PHP — exception P-21)
Bootstrap      → all layers
all layers     → Common          (Common → nothing but the language, date libraries and the core's base enum trait)
```

Forbidden (in review — the case tag: `domain-cross-domain-access`, `domain-module-cross-import`, `workflow-calls-workflow`, `service-direct-db-query`…; a case without its own tag — `layer-dependency-forbidden`): `Domain → Infrastructure | Entrypoint | Workflow`, `Workflow → Entrypoint | Workflow`, `Infrastructure → Entrypoint`, `Entrypoint → Bootstrap`, `Context A → Context B`.

<a id="domain-no-infra"></a>**The domain does not depend on Infrastructure** — overridable by a module: an SDK whose design requires `Domain → Infrastructure` (e.g. the repository interface returns an Infrastructure ORM model) declares it in its manifest with a reason (`core/modules.md`, «Rule override»); the other prohibitions of this section still apply. `slots.py` prints project overrides under the slot table.

> **PHP stack exception (decision P-21):** an external system adapter in `Infrastructure/` may import (`implements`) the **workflow's port interface** if a workflow declared the port («Dependencies» below). Only the port interface — no classes, DTOs or anything else from the workflow. Not needed in Go: implementation is implicit.

## Layer rules shared by stacks

On classes — slot `conventions`; the rule itself — here only (O-12).

- **Business logic — in Service, Command/Query and workflow.** Entrypoint, repository, mapper and DB model make no business decisions: no branching on business rules, no computing or fetching extra data "along the way". A rule about the object itself (is a state transition allowed) — an entity or model method (`architecture/entity.md`, «State transition»), called by the service.
- **Storage — only via repositories.** Only Infrastructure talks to the DB, cache, broker, files and external HTTP. Service, Command/Query, workflow, handler and consumer use the repository interface; a direct query (`DB::`, `Model::where`, `gorm.`, Redis client) in them — tag `service-direct-db-query` (one for all layers). A needed query — a method in the repository of the domain owning the table. Checked by the stack analyzer where its rule table (slot `lint`) has the tag, otherwise by grep (slot `review.checks`, `#db-query-grep`).
- **Repository contract.** A repository only reads and writes: builds the query, maps a row to an entity/model, returns the result. It does not decide by values (`if status == …`), transform data for the consumer (`keyBy`, discounts, formatting), call other repositories and services, or throw business exceptions. "Not found" — `null`/`nil, nil`, not an error: the caller decides; no `*OrFail` methods in repository or service (`service-thin-wrapper`). No combined `FindOrCreate`/`CreateOrUpdate` — two methods, the choice in the service; a batch `upsert` in one SQL without decisions in code is allowed. A write takes typed data — DTO or arguments, not a column map (`core/style.md`, «Data between layers»). Every query has a timeout (`patterns/performance.md`).
- **No wrappers over a single call** (tag `service-thin-wrapper`). No method that only calls one repository method or one check for internal use (`*OrFail`, `assertValid`, `getById` over its own repository): lookup and reacting to "not found" are different responsibilities. At the call site — the call, an explicit result check and exception/error; inside a service — the repository directly, a workflow takes the repository directly (O-7). Allowed: a public service method giving the entrypoint a record (`findById` → record or "not found"): the entrypoint has no repository access and translates "not found" → 404 itself; owned data — with scope («Record ownership by scope — two cases»).
- **Thin entrypoint** (general — slot `architecture` (`modularity`), `#thin-edge`). Handler/controller/consumer: binding and format check → map to DTO → one call of a service, Command or workflow → response. No business branching, storage queries or array building; its only logic — translating the result into the protocol (`null` → 404, exception → response code). The response wrapper (`success`/`data`) comes from SDK middleware (Go SDK — `FormattedResponseMiddleware` + `response.*`, a PHP SDK — its response middleware), without an SDK — own response component (`core/style.md`, «Technical mechanics — as a component»; module reference example, slot `example`); not built in handler code (`architecture/rest-api.md`, «Response format»).
- **DI — only at composition.** The container is used in Bootstrap (Go — core, modules' `app.go` and `module.go`, factories get dependencies as arguments: slot `structure`, «Bootstrap / Application Layer»; PHP — `definitions.php`/providers); domain, workflow, infrastructure and entrypoints get dependencies via the constructor; infrastructure (storage, external systems, transactions) — as interfaces. Go: domain services and Commands may be taken as a concrete type — a service interface only when needed (multiple business-logic implementations are rare), declared by the consumer (slot `sdk.topics`, topic `workflow`); PHP: `ServiceInterface` — always, for test substitution and interface binding in `definitions.php` (slot `conventions`, `#interfaces`). Resolving from the container in business code (`di.Resolve`, `app()`, `resolve()`) — `di-resolve-in-business-code`; exception — places without a constructor per stack rules (PHP: migrations and `Artisan::command()` — `app(...)`, slot `conventions`, `#no-service-locator`). Go: the constructor returns a concrete type, the consumer declares the interface (`../../software/architecture/contracts.md`); PHP: `ServiceInterface` lives with the owner, next to the service.
- **A repository method — one query** (tag `repository-multi-query`). A public repository method runs exactly one storage query: one `SELECT`, `UPDATE`, `DELETE`, `INSERT` or `upsert`. "Select → write based on the result" is business logic, even with trivial steps: lock rows and delete them, read a model and save it, delete and insert, insert and re-read. Each step — its own repository method; step order and transaction — in service, Command or workflow (`patterns/transactions.md`). A `FOR UPDATE` lock works only inside the caller's transaction, so a `lock…` method is not called without one.
  - Update — one `UPDATE … WHERE`, not "read model → change → save". Need the written result — `RETURNING` in the same query; need to know whether the row was found — the affected row count.
  - A paginated select (`count` + page in one paginator call) counts as one query; so does a batch `upsert` or multi-row `INSERT` in one SQL.
  - Every parameter of a public method takes part in its query (tag `repository-param-unused`): `unsetDefault(int $id)` without `$id` in the condition is an `UPDATE` of every row.
  Syntax — slot `conventions#one-query`.
- **The query is visible whole** (tag `query-split-into-pieces`). A repository method builds its query in one place top to bottom: source → conditions → inline subqueries → sorting → columns → mapping. No query pieces in separate functions/methods (`activeQuery()`, `applyFilter(builder)`, a shared `baseSelect`), no column-list constants, no model scopes — columns are explicit in every query; when the column list may be omitted (all model columns, one whole record) — stack rule, slot `conventions#query-whole`. List filters — in sequence in the same method. Exceptions — one function each: the access (visibility) condition embedded in every query of a scope — a security rule that must not diverge between copies; a predicate built from a user condition tree (search language) — `{what}_predicate.go`.
  - The same **subquery** (`EXISTS`, subquery in `SELECT`/`FROM`/`JOIN`/`IN`) in two or three methods is allowed; in four or more — a different method with a different meaning or selection is needed, not a helper. Joins and simple conditions (owner, active by dates, recipient, "with deleted") are not limited: repeated in every method that needs them, not extracted.
  - A query longer than a screen (guide ~40 lines) or needing three or more subqueries over other modules' tables — split into several repository methods (each over its own module's tables); the service or workflow calls them via interfaces and combines the **ready results** in a batch by id. The service/workflow does not write or extend the query — no SQL, no builder, no condition piece passed from a repository (`service-direct-db-query`).
  - No condition piece from outside either: a helper, service or workflow does not pass the repository a function or builder with a condition ("all by condition" with a closure) — the condition becomes a repository method (`allByIds(ids)`), visible only there.
  - A private helper collecting **values** for a write (`SET` fields from a DTO) is not a query piece and is allowed.
  Syntax — slot `conventions#query-whole`.
- **Model/entity without infrastructure behavior.** A domain entity and a DB model have no queries, scopes, static "find", or side effects in hooks; a business rule about the object — entity method or service (`architecture/entity.md`), selection — repository.

## Domain and module

Domain, module, path `{domain}/{module}`, module boundaries, dependencies inward, where interfaces and where scenario, shared business glossary — `../../software/architecture/modularity.md`. On the server:

- Linking modules **within one domain** — Command/Query in the domain; linking **different domains** — workflow (`cross-domain.md`). A Command/Query needing several modules of its domain lives in the **module that owns the result** and gets the others via interfaces (decision O-6): `{action}_command` → `domains/{domain}/{result-owner-module}/`.

## Context (audience)

- An entrypoint context — whom the API is for, e.g. `admin`, `client`/`mobile`, `integration`, `partner`. The full list, incl. service contexts (Go — `consumer`, `system`; PHP — `Console`, `Queue`), — slot `structure`, authoritative. No `internal` directory for a context (in Go it closes the package — slot `structure`, «Entrypoint Layer», `#internal-dir`).
- Contexts are different products: logic differing between two contexts — different implementations, not an `if` on role or a "universal" service with flags. A context implementation uses the shared one via interface — does not inherit or override it; the shared one is not changed for a context (P-13); location and naming — slot `conventions#context-logic`.
- One endpoint for two audiences — two directories.

## Validation, access and data filter — three different responsibilities (O-11)

| What | Where | Answers | Response on violation |
|---|---|---|---|
| **Input validation** | entrypoint Request / DTO binding | is the data in the right format? (types, required, bounds, enum) | 422 |
| **Access** | middleware (interceptor) of its context | is this user allowed? (authentication; role/permission for the operation; ownership of building/organization/record from the header **and** from request parameters) | 401 / 403 |
| **Data filter** | service → repository | which records to return/change within the allowed bounds | foreign record by id — 404 |

- **Input validation does not hit storage** (tag `request-queries-db`): not via a validator rule, own check, or data preparation before or after it — validation would depend on the DB schema, bypass repository and domain, be absent for console and queue calls, and race with the write. Existence, uniqueness and ownership — per table «Measures by layer» below.
- **No access check in validation** (`request-access-check`). The validator does not fetch permissions from storage or duplicate middleware; a rule "building available to the user" in a Request is an error.
- **Middleware puts ready context** (allowed buildings, organization) into the request context, not the request data: PHP — `$request->attributes`, Go — `context.Context`. The client cannot spoof it, body fields are not overwritten.
- **The service gets the context as an ordinary filter** (`buildingIds`; PHP — null for unrestricted, Go — `{Owner}Scope{All: true}`, in the reference example `ParkingScope`), applies it in the storage query and knows nothing about users and permissions.
- Reading the context without middleware on the route — a configuration error (exception), not "unrestricted".
- **The current user** is taken from the request in the entrypoint and passed to domain and workflow as a parameter (id or object); no global authentication access (facade, current-user singleton) in domain and workflow — they are also called from console and queue.
- **Record ownership by scope — two cases**:
  1. **The owner entity id came in the request** (`{owner}_id` in query or body, in the reference example `parking_id`: list filter, create, moving a record) — middleware checks it against those available to the actor; not among them — **403** before the handler; present — goes to the service as an ordinary filter/DTO field. Middleware and handler check the same owner id value: if they parse the body differently, the id is bypassed via a body the handler parsed but the middleware did not. Go (middleware reads the body itself): on routes with a body — JSON only (otherwise 415), strict parsing — exactly one object (broken JSON, a repeated owner id key in any case — 400; trailing data and a second object — 400, unless the handler's binding rejects them itself: Go SDK http-core ≥ v1.9.0 — 422), size limited (larger — 413) (tags `request-body-not-strict`, `missing-body-limit`), the create handler also checks the owner id from the DTO against scope (the JSON-and-limit middleware of a route with a body and `ResolveAdminParkingsMiddleware` of the Go reference example, slot `example`). The scope middleware — only where the owner id comes in the request: a route without an owner gets the body check alone. PHP: middleware and `FormRequest::validated()` read the same Laravel request data — no separate strict parsing needed.
  2. **Only the record ID** (`/tariffs/42`) — middleware puts the available owners into the context ("unrestricted" for super-admin: Go — `{Owner}Scope{All: true}`, slot `conventions`, `#scope-type`; PHP — `null`); the entrypoint passes it to service/Command/workflow as an argument (in a list — as a filter field), the service — to the repository; the repository adds a query condition (`WHERE id = ? AND {owner}_id IN (…)`, for "unrestricted" — none); not found — **404**, as if nonexistent (403 would reveal the record exists). An empty list (actor has no buildings) is not "unrestricted": the query finds nothing.
  - **Write after the access check — by `id`.** Scope is mandatory where access is checked: reading or looking up the record before a change (`GetByID(ctx, id, scope)`, `findById($id, $scopeIds)`). The change or delete after that check is by `id` (`Update(ctx, id, patch)`, `SetDefault(ctx, id)`); no need to repeat the scope in the `UPDATE`/`DELETE` condition. Finding (`broken-access-control`) — change or delete by `id` from the request without a prior scoped read. Scope in the write's own condition without a read (`UPDATE … WHERE id = ? AND {owner}_id IN (…)`, not found — 404) is also an access check, not a finding. A state condition in `UPDATE` (`WHERE id = ? AND status = …`) is about races, not access (`architecture/entity.md`, «State transition»).
    ```
    // bad: write by id from the request, access not checked
    repository.Update(ctx, id, patch)
    // good: access — scoped read, write — by id
    tariff, err := repository.GetByID(ctx, id, scope)
    if err != nil { return err }
    if tariff == nil { return notFound }                // missing or foreign — 404
    return repository.Update(ctx, tariff.ID, patch)
    ```
  - **Cache by ID** stores the record without scope: after a cache read the service checks its owner field (`{owner}_id`) against the scope by the same rule (outside — 404, storage not queried). No scoped cache key needed; without the check the cache serves a foreign record.
  - Without scope: a method without a scope parameter (`findById(int $id)`) — only data without an owner (reference data, shared settings). Owned data is read unrestricted by internal entrypoints (consumer, console) and by a machine call without a user (context `integration`, client confirmed by signature or API key; example — the Go reference example (slot `example`), `internal/entrypoints/integration/http/billing/tariff/handler.go`): same method with scope, passed explicitly — Go `{Owner}Scope{All: true}` (slot `conventions`, `#scope-type`; `nil`/zero value is not "unrestricted"), PHP — explicit `null` argument. Other owned data — with scope per this scheme.
- **Roles and permissions for an operation — middleware on the route, before the controller** (otherwise — `access-check-outside-middleware`). "May this role/permission call this operation" is attached to the route (group) as named middleware with the permission name. Permissions are grouped by module: `{prefix}.{context}.{module}` on the module's route group, prefix — the subproject in a PHP monolith, in Go and a standalone service — the short product name (in the reference example `parking`); per-action permissions (`….{module}.view`/`.create`/`.update`) — only when read and write must be split by role (decision in `design.md`); controller/handler, service, Command, workflow, repository do not check or know roles and permissions. A request without permission is thus cut off before validation and DB queries.
  ```
  // bad — in a controller/handler or service
  if (!$user->hasPermission('tariffs.update')) { throw ... }      if !admin.HasPermission("tariffs.update") { ... }
  // good — on the route
  Route::put(...)->middleware('permission:parking.admin.tariffs.update')         group.PUT(..., middleware.RequirePermissionMiddleware("parking.admin.tariffs.update"), h.Update)
  ```
  Neighboring cases:
  - **Logic differs by role/audience** (admin sees more fields, can do what a client cannot) — different contexts: a separate endpoint and `{Context}{Entity}Service` (see «Context» above), not `if ($user->isAdmin())` in the service.
  - **Access to a specific record** (own building/organization) — middleware puts bounds into the context, the service filters by them, a foreign record — 404; owner id from the request — 403 in middleware («Record ownership by scope — two cases» above).
  - **Console, cron, consumer** — internal entrypoints, no role check; a message carrying a user action had its permission checked where it was accepted (the producer's HTTP entry).
  - **Machine call** (integration signature, service token) — own authentication middleware; user permissions do not apply, the skip is explicit in the permission middleware (e.g. `IsMachineCaller`, set by machine-call authentication and honored by the permission middleware).

### Measures by layer

Every measure from `threats.md`, `design.md` and code goes into its layer per this table, not per the legacy pattern (`approaches/process/legacy-refactor.md`, «What carries over»). A measure in the wrong layer — a finding of the same level as in code. Stack syntax and examples — slot `security`, «Measures by layer».

| Measure | Layer |
|---|---|
| Format: types, required, bounds, enum, shape of nested collections | entrypoint validation (Request / binding) — no storage queries |
| Role/permission for the operation; building/organization from header and parameters | context middleware → request context |
| Existence of a related record | service/workflow via repository; another domain's entity — workflow via that domain's repository (O-7); filtering own records by another domain's table — a read-only subquery in own repository (`cross-domain.md`, «Rules») |
| Record ownership by actor scope | filter in the repository query; scope without an "unrestricted" default (`scope-param-defaults-unrestricted`): an unset scope is not "all records", "unrestricted" is set only explicitly — `null` argument in PHP; in Go the zero value (`nil`) is exactly such a default, so the form is a scope type with an explicit flag (slot `conventions`, `#scope-type`); cache read by ID — scope check after the read; owner id from request parameters — row above (403) |
| Uniqueness | unique index + catching the violation → 422; a check in the service — for a clear message, not as protection (`patterns/concurrency.md`) |
| Input values: ranges, relations between DTO fields (no DB data) | `{E}DtoValidator` / `{entity}_validator.go` (O-18) |
| State and transition rules | domain model methods: Go and PHP without SDK — entities, PHP on an SDK with Eloquent models in the domain — Eloquent models; Service/Command/Workflow call them (O-26, `architecture/entity.md`) |

In code — slot `conventions`: PHP — `#request-limits`, `#access-middleware`, Go — `#thin-handler`, `#scope-type`.

## Service, Command/Query, Workflow

Different things, not stages of one thing:

| | What it is | Where it lives | Bounds |
|---|---|---|---|
| **Service** | module operations (CRUD and simple business logic) | domain/module | one domain |
| **Command / Query** | **the same service** extracted into a separate class when an operation is too big for the service: Command — change, Query — read. One class — one operation | domain/module, next to the service | one domain |
| **Workflow** | aggregate **cross-domain** logic: a scenario needing 2+ domains | workflow layer | several domains |
| **Validator** | checking DTO input values (`{E}DtoValidator`): ranges and relations between fields, returns per-field errors, the caller throws (Go: an unexported single-field validator returns a ready 422 — slot `sdk.topics`, topic `domain`, «{entity}_validator.go — input values (O-18)»). **Not a service** — no dependencies, storage, repositories or DI | domain/module: PHP — folder `Validators/`, Go — file `{entity}_validator.go` in the module package (a separate package would cause an import cycle with the DTO). State and transition rules — not here but in model methods (`architecture/entity.md`, O-26) | one DTO |

How to choose:

1. Operation within one domain, small → a module service method.
2. Operation within one domain, big (many steps, dependencies, branches) → Command (change) / Query (read) in the same module.
3. A scenario touches 2+ domains → Workflow. Because it is cross-domain, not because it is "big".

Domains are counted transitively: what the workflow uses directly and through its helper classes (assemblers, mappers in its folder); shared technical and component folders (`Core/`, `Common/`, components) and modules of one domain are not separate domains. A composite read result of one domain (entity + relations + attached media) — in that domain's module (service/Query and its result DTO), not in the workflow layer: workflow results hold data of 2+ domains (`workflow-single-domain`).

The validator is called by service, Command and workflow — where the DTO is written; a state rule — by calling the model method, not own status comparison. Checks needing data (existence, uniqueness, scope ownership) — in service/workflow via repository, not the validator (slot `security`, «Measures by layer»).

A new layer or component type absent from this table and slot `structure` is not created silently: ask the user and add a line to the task's `rules-log.md`.

### Dependencies

Decision O-7:
- **Workflow** — an aggregate over domains: may take **repositories and services of any domain directly** via the constructor. Transaction — by the general rule: when the scenario makes more than one modifying query (O-8, `patterns/transactions.md`).
  - **Self-contained:** does not call or depend on other workflows (`workflow-calls-workflow`) — each has its own scenario and transaction (if needed).
  - Holds its own aggregate business logic — rules and checks spanning several domains and belonging to none alone; calls domain repositories itself, incl. inside its own transaction, if any.
  - **Logic shared by two workflows** — its parts go to services, Command/Query or repositories of the domains they belong to, both workflows call them; the whole scenario is not copied into another workflow. Aggregate logic belonging to several domains and needed by two workflows is repeated in each; small steps — `core/style.md`, «Code form». Anti-example: `Build{E}CardsWorkflow` — one domain's card assembly as a workflow called by other workflows; right — a method of that domain's service/Query, the consumers are workflows of other domains (`workflow-single-domain`, `workflow-calls-workflow`).
  - **DB tables always belong to a domain:** a needed query — a method in the repository of the domain owning the table (`cross-domain.md`); own query to a table in a workflow — `service-direct-db-query`.
  - **Own interface dependencies — as for a domain service:** transaction, system dependencies (time, ID), external system port — if it does not duplicate the domain. A port to this external system already in the domain — use it; a workflow port getting a second consumer (workflow or domain) moves to the domain the external system belongs to. **Exception to "the consumer declares the interface":** a port serving this domain's data (reference data, limits, domain registry — `PriceLimitRepository` of domain `billing` in the Go reference example) is declared in the domain, even if only a workflow uses it now. Port signature types — from Domain or Common, not Infrastructure or workflow DTOs: the adapter imports only Domain and Common (PHP — plus the port interface itself, P-21). The port is called outside the transaction (`patterns/transactions.md`, «No side effects inside a transaction»). Duplicating a domain port — `workflow-duplicates-domain-port`. File layout — per stack (Go — slot `sdk.topics`, topic `workflow`).
- **Command/Query and Service** live in the domain: take only repositories of **their own** domain; another domain's repository or service is unavailable — such a scenario moves to a workflow. Modules of their own domain — via interfaces (O-6).

- **Shared business glossary — `Common`** (rule — `../../software/architecture/modularity.md`, «Shared business glossary»). On the server: PHP — `{subproject}/Common/`, Go — `internal/common/`; the shared scope type (Go `{Owner}Scope`, slot `conventions`, `#scope-type`) is also glossary; the core's base enum trait is also an allowed dependency; Command/Query, processes, scenario DTOs — not in `Common`: a rule needed by two domains — workflow; the move also touches middleware. Not `Core`: it is technical (transactions, pagination); `Domains/Shared` with logic is forbidden (P-11) — `Common` is limited to a glossary so as not to become one.
- **Shared among modules of one domain — the domain's `Common`** (rule — same place). On the server: linking sibling modules — DI: Go — the module's `modules.go` (slot `structure`), PHP — interface in the consumer module and binding to the sibling's class in `definitions.php` (slot `structure`, «Link between modules of one domain»); path — Go `internal/domains/{domain}/common/`, PHP `Domains/{Domain}/Common/`.

Errors: cross-domain logic in a Command/Query or a domain service, incl. another domain's repository/service in their constructor — `domain-cross-domain-access`; a single-domain operation moved to a workflow — `workflow-single-domain` (place — the domain's Command/Query).
