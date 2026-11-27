# Architecture context

Architecture rules, structure and conventions: where code goes, layers and dependencies.

---

<a id="layers"></a>
## Layers and dependencies

Clean Architecture: dependencies point inward, toward Domain.

```
┌─────────────────────────────────────────┐
│         Application / Bootstrap         │  ← wires everything together
├─────────────────────────────────────────┤
│             Entrypoint Layer            │  ← HTTP handlers, RabbitMQ consumers
├─────────────────────────────────────────┤
│            Workflow Layer (*)           │  ← cross-domain orchestration
├─────────────────────────────────────────┤
│               Domain Layer              │  ← business logic, interfaces
├─────────────────────────────────────────┤
│           Infrastructure Layer          │  ← Postgres, Redis, HTTP client
└─────────────────────────────────────────┘

(*) optional layer — only for cross-domain scenarios
```

**Layer dependencies** (violation — the case's tag or `layer-dependency-forbidden`, `approaches/process/review-tags.md`) — `../backend/architecture/layers.md`, «Dependency direction» and «Dependencies» (O-7, workflow). Go specifics:
- `internal/common` → only the standard library and `common` itself (`../software/architecture/modularity.md`, «Shared business glossary»; boundary test — `review-checks.md`);
- Infrastructure implements domain interfaces and the workflow port implicitly, without importing workflow;
- `domains/{A}` → `domains/{B}` — forbidden: a concept of two domains goes to `internal/common`, a scenario of two domains — to workflow;
- `domains/{domain}/{A}` → `domains/{domain}/{B}` (sibling module of the same domain) — forbidden: what modules share goes to `domains/{domain}/common/` (boundaries as for `internal/common`, plus `internal/common` itself), a link — an interface in `modules.go` (`../backend/architecture/layers.md`, «Dependencies»);
- `pkg/` → not `internal/**` (section «pkg/ — shared code without a domain»).

---

<a id="layer-contents"></a>
## Layer responsibilities

### Domain Layer
- **What**: business logic, independent of DB, HTTP and external systems.
- **Contents**: `entity.go` (domain model without ORM/JSON tags), `repository.go` (interface), `service.go` (business operations via the repository interface); as needed — `dto.go`, `enum.go` (module constants), `errors.go`, `{action}_command.go`, `{action}_query.go`, `{entity}_validator.go`, `tx_manager.go`, `modules.go`, `system.go` (`conventions.md` items 12, 13, 16), `{value}.go` (Value Object with its own methods, `../backend/architecture/entity.md`, «Value Object»), `{calculation}.go` (pure calculation over domain types, no I/O).
- **Rule**: domain declares the Repository interface; infrastructure implements it.

### Infrastructure Layer
- **What**: integrations with external systems.
- **Contents**: `model.go` (GORM/JSON model), `repository.go` (implements the domain interface), `mapper.go` (Model ↔ Domain entity); an adapter of a non-storage port — a file named by the port's role (`publisher.go`, `publisher_definition.go`, `notifier.go`, `verifier.go`; `../backend/architecture/integrations.md`); a second port of the same technology — `{what}_repository.go` (`search_repository.go`, `quota_repository.go`) next to `repository.go`; a SQL fragment builder of a query contract (search predicate) — `{what}_predicate.go` in the repository package.
- **Rule**: a mapper is mandatory on every layer; no direct struct dependencies between layers.

### Entrypoint Layer
- **What**: HTTP, RabbitMQ, console commands.
- **Contents**: `handler.go`, `routes.go`, `request.go`, `response.go`, `mapper.go`, `{module}_consumer.go`, `consumer_registry.go`, `session.go` (WebSocket), `{module}_command.go` (console), `dto.go` — types the bootstrap fills (middleware settings, the middleware set of routes, healthcheck dependencies; `conventions.md` item 13), `enum.go` — package constants; context middleware — `http/middleware/{purpose}.go` («Middleware» below).
- **The same response types in two entry point packages** — a copy per package; exact-JSON tests of both keep them equal; no «shared component?» stop (`approaches/process/subagent.md`). A shared package `entrypoints/{context}/http/common/` — from the third use.
- **Path**: HTTP — `internal/entrypoints/{context}/http/{domain}/{module}/`, RabbitMQ — `internal/entrypoints/{context}/rabbit/{domain}/{module}/`, WebSocket — `internal/entrypoints/{context}/ws/{domain}/{module}/`, other transport (pub/sub) — `internal/entrypoints/{context}/{transport}/{domain}/{module}/`, ticker — `internal/entrypoints/system/ticker/{domain}/{module}/`, console — `internal/entrypoints/system/console/{domain}/{module}/` (`entrypoints/admin/http/billing/tariff/`, `entrypoints/consumer/rabbit/billing/tariff/`, `entrypoints/system/console/billing/outboxtariffevent/` in `examples/tariff`).
- **Realtime gateway** (domain events fanned out to WebSocket or pub/sub connections) — an entry point of its transport (`ws/`, `pubsub/`), not a domain or infrastructure package.
- **WebSocket** — own transport: files as for HTTP (`handler.go` — opening the connection and parsing messages, `routes.go`, `request.go`, `response.go`, `mapper.go`) plus `session.go` — connection lifecycle (open, read/write, close). The connection ctx is created on open, stored in the session, cancelled on close; messages are handled with the session ctx (SDK callbacks have no ctx). The only exception to `conventions.md` item 2 (`context-not-propagated`): no other struct stores ctx.
- **Incoming protocol library adapter** (an OIDC provider's `op.Storage`, provider callbacks) — an entry point `entrypoints/{context}/http/{domain}/{module}/`, a file per role (`storage.go`, `provider.go`), calling only services and workflows; parsing `Authorization` and client credentials — `request.go`; library type wrappers — a file per role, not `mapper.go`.
- **Server-rendered HTML pages** — transport `page`: `entrypoints/{context}/page/{domain}/{module}/`, templates `templates/*.html` via `embed`, page texts — `enum.go`; a form route accepts `application/x-www-form-urlencoded` with a body limit and a CSRF token (the exception to «Routes with a body» below).
- **Periodic task in the process** — `entrypoints/system/ticker/{domain}/{module}/{what}_ticker.go` (type `{What}Ticker`, a file per loop; `{module}_consumer.go` — only a broker consumer), the scheduler — own kernel `app/kernel/ticker/`; a scheduled console command on an image without cron — flag `--every <duration>`: a ticker under `signal.NotifyContext`, a failed pass reported (`errorreporter`), the loop goes on.
- **Routes with a body** (`POST`/`PUT`/`PATCH` with a request body) — the body middleware on the route (`RequireJSONBodyMiddleware` of the reference example): only JSON (otherwise 415; exception — form routes of server pages above; `ValidateRequestBody` still binds XML, YAML, TOML, msgpack, protobuf by `Content-Type`) (`request-body-not-strict`); the size limit (larger — 413) and one object — `ValidateRequestBody`: http-core ≥ v1.11.0 — 10 MiB, ≥ v1.9.0 — data after the object — 422; older — the middleware reads the body with its own limit (`pkg/requestbody`) and checks the object (`missing-body-limit`). The owner scope middleware (`ResolveAdminParkingsMiddleware`) — only on a group whose requests carry the owner id, not for the body check: it reads the body itself — JSON, the limit, a repeated owner id key — 400 (`../backend/architecture/layers.md`, «Record ownership by scope — two cases»).
- **Order in a handler**: validation → Request→Domain mapping → service/workflow call → Domain→Response mapping → HTTP response via `response.*`. No business logic or storage queries; mapping — only in `mapper.go`; every endpoint has Swagger annotations. `handler.go` holds the `Handler` type, its `New…` constructor and endpoint methods only: no free functions — mapping (Request→Domain, Client→Scope) goes to `mapper.go`, request parsing (path parameter, body) — to `request.go`, a function over one type — its method in the type's file (`free-function-in-handler`). HTTP — `sdk/entrypoint/http.md`, RabbitMQ — `sdk/entrypoint/rabbit.md`.
- **`{context}`** — the API audience or entry point (e.g. `admin`, `client`, `public`, `integration`, `partner`, `consumer` — for event consumers). No `internal` directory as context: it hides the package from `app/bootstrap` (`entrypoints/internal/rabbit/...` does not compile; language [#internal-dir](../go/structure.md#internal-dir)) — broker event consumers use context `consumer` (`entrypoints/consumer/rabbit/{domain}/{module}/`), webhooks and inter-service HTTP — `integration`. Service endpoints (health, ready, metrics) — context `system`, with the transport in the path: `entrypoints/system/http/healthcheck` (decision G-4); `entrypoints/system/healthcheck` without `http/` is the old form. Chosen by *who* the endpoint is for; one endpoint for different audiences — different directories.
- **Console** (cron, manual operations, migrations) — its own application and bootstrap: a separate binary `cmd/console` — `PostgresKernel`, when publishing to the broker `RabbitKernel` with `EnablePublisher()`, `ConsoleKernel` (`console-core/pkg/app.NewConsoleKernel`, `sdk/capabilities.md`). A console module — `internal/console/bootstrap/{domain}/{module}/`, modelled on the server `app/bootstrap/`: `module.go` with field `Console *consoleapp.ConsoleKernel`, its own factories and `config.go` as needed, `commands_factory.go` (cobra commands from the domain's Command/services) → `m.Console.AddCommand(...)` in `Init` before the kernel's `Start`. The server `app/bootstrap/{domain}/{module}/module.go` has no `Console` and no `commands_factory.go`. A command needing a sibling module's service — that module's console bootstrap builds it and provides it via DI («Bootstrap module dependencies» below); the server bootstrap is not plugged into the console. The console repeating the server's assembly — constructor calls, transaction managers, an adapter picked by the owner's `Load{Name}()` value — is assembly, not a shared mechanic: no «shared component?» stop (`approaches/process/subagent.md`) for it. `migrate` runs in the same console app and its modules read their config in `Init`: a migrations run (a deploy Job) gets the console's full env, the same as its cron. A command — `New{Action}Command(...) *cobra.Command`, `Use: "{module-kebab}:{action}"` (`outbox-tariff-event:retry`), thin: one domain Command call, result to the log. Console app assembly — `internal/console/app.go` (`cmd/console/main.go` calls `console.NewApp()`, `RunAll()`, `Close()`): kernels, `migrate`, console modules from `internal/console/bootstrap/`; a one-off command has no `WaitForShutdown` — `Close()` closes kernel connections in reverse order. The `migrate` command (`up`, `down`, `down-to <id>`) — `internal/console/migrate.go`, added to `ConsoleKernel` directly in `console/app.go`, without a module or `commands_factory` (migrations are service-wide). Reference example — `examples/tariff`: `cmd/console/main.go`, `internal/console/{app,migrate}.go`, `internal/console/bootstrap/billing/outboxtariffevent/{module,commands_factory}.go`, `entrypoints/system/console/billing/outboxtariffevent/outbox_tariff_event_command.go`, the reference example README.
- **Migrations** — `internal/migrations/`: file `{YYYYMMDDHHMMSS}_{what_it_does}.go` (`20261020100100_create_outbox_tariff_events_table.go`) with function `migration{YYYYMMDDHHMMSS}() *migration.Migration` (`db-core/pkg/migration`), `ID` — file name without `.go` (`20261020100000_add_is_active_to_tariffs_table`), `Migrate` and `Rollback`; `registry.go` — `All()` in apply order, run by the console command via `postgres-core/pkg/app.NewMigrator(db, migrations.All()...)` (the kernel does not run migrations). Reference example — `examples/tariff/internal/migrations/`.
- **Middleware** — `internal/entrypoints/{context}/http/middleware/`, one per context (`admin`, `integration`): file by purpose in snake_case (`jwt_auth.go`, `require_permission.go`, `resolve_admin_parkings.go`, `signature_auth.go`, `api_key.go`), function with the `Middleware` suffix, as in the SDK (`middleware.CorsMiddleware`): `JWTAuthMiddleware(...) gin.HandlerFunc`, `RequirePermissionMiddleware(permission string)`. A value middleware puts into the context (actor, scope) is written and read by functions of the same package (`ParkingScopeFromContext(ctx)`, `AdminFromContext(ctx)`); no value — an error, not "unrestricted" or `nil`. The domain does not read the context: no `context.go` in a domain module, a service gets the actor or scope as a parameter. Dependencies (domain service, settings) — as arguments; the module's `routes.go` attaches the middleware to routes, `module.go` builds it (service from DI) and passes it to `SetRoutes` as an argument («Bootstrap / Application Layer», «Module routes»). Reference example — `examples/tariff/internal/entrypoints/admin/http/middleware/`, `examples/tariff/internal/entrypoints/integration/http/middleware/`.

### Workflow Layer *(optional)*
- **What**: orchestrates domain services for a business process owned by no single domain.
- **Contents**: `{specific_action}_workflow.go` (orchestrator), `dto.go` (Input/Result), `tx_manager.go` (transaction interface, if the workflow makes more than one modifying query — O-8); as needed — `repository.go` / `system.go` (an external system port the domain lacks, and system dependencies — by the criterion of `conventions.md` item 12, `sdk/workflow.md`). `{name}_cache.go` — an in-process cache that several workflows of the package share. Its type has a `New{Name}Cache` constructor. `workflows_factory.go` builds it once and passes it to each workflow's constructor. No package-level variable. Access under `sync.Mutex` (`data-race`). A cache of domain data — the domain's `CacheRepository`; a Redis cache of a workflow port — an adapter in Infrastructure.
- **Rules**: depends only on Domain — takes domain repositories as interfaces, domain services and Commands as a concrete type (O-7, `sdk/workflow.md`); knows nothing of HTTP/Gin/queues and infrastructure. One workflow — one exported method `Exec`. A second operation (e.g. `Admit`) — a separate `{action}_workflow.go` in the same package; shared state goes to both constructors. Self-sufficiency, aggregate logic, tables — belong to the domain — `../backend/architecture/layers.md`, «Dependencies»; the workflow declares its own interfaces only for what domains lack (`TxManager`, system dependencies, external system port — `sdk/workflow.md`; `sdk/domain.md`, «Cross-domain dependency»).
- **When to use**: only for an operation spanning 2+ domains as equal participants. A single-domain operation — even multi-step or called from several entry points (HTTP + Consumer) — is a domain Command/Query (`../backend/architecture/layers.md`, «How to choose»; G-1).

### Bootstrap / Application Layer
- **What**: creates dependencies, registers routes and consumers.
- **Contents**: `app.go`, `kernel/{name}/` (own kernel — when the SDK kernels lack the needed one; registered in `app.go` next to SDK kernels; sentinels and constants — in `kernel.go`, as in SDK kernels, `errors.go`/`enum.go` — only when the package has several files), `{module}/module.go`, `{module}/config.go` (module config from env — external systems, limits), `{module}/repositories_factory.go`, `{module}/services_factory.go`, `{module}/workflows_factory.go` (if there is a workflow), `{module}/handlers_factory.go`, `{module}/consumers_factory.go`; console module — `internal/console/bootstrap/` («Console» in «Entrypoint Layer»).
- <a id="healthcheck-probes"></a>**Healthcheck probes** — the DB, Redis and broker pings are built in bootstrap (`internal/app/bootstrap/system/healthcheck/module.go`: clients from the SDK containers, probe functions passed to the handler); the entry point `internal/entrypoints/system/http/healthcheck/` only answers with what it was given — a client or ping in `entrypoints/**` is `service-direct-db-query` (reference example — `examples/tariff/`).
- **DI container — only in assembly** (`../backend/architecture/layers.md`, «Layer rules shared by stacks»): `a.Container` and `gosdk-*/pkg/di` packages — only in `internal/app/kernel/` (own kernels), `internal/app/app.go`, `internal/console/app.go` and `module.go` of bootstrap modules, server and console; factories, `config.go`, `routes.go`, handlers, middleware and other layers get the dependency as an argument. Tag `di-resolve-in-business-code`, checked by `gocheck` (`lint/RULES.md`).
- **Module routes:** `module.go` takes the router from DI (`httpDI.GetRouter(a.Container)`), configures it, builds auth middleware with domain services (`adminmiddleware.JWTAuthMiddleware(adminService)`) and passes everything to the entry point's `SetRoutes(a, router, handler, auth…)`; `a` in `SetRoutes` — only for SDK middleware (`RequestInfoMiddleware(a)`, `MetricsMiddleware(a)`). Router-wide middleware (CORS) — in `app.go` before module registration, once; shared router settings (`router.SetTrustedProxies(...)`, `router.RemoteIPHeaders`) — explicitly in `module.go` of every module with routes; the value — `Load{Name}()` of the setting's owner module («One setting — one place» below). Group, middleware chain and routes — `sdk/entrypoint/http.md`, «routes.go». Reference example — `examples/tariff/internal/app/bootstrap/billing/tariff/module.go`.
- **One setting — one place:** an env variable used by several processes or modules (service and console, two modules) is declared and read by `config.go` of the owner module; other bootstraps take the value from it, not reading the variable themselves (name, requiredness, default do not diverge). Reference example — `OUTBOX_TARIFF_EVENT_MAX_ATTEMPTS` in `modules/gosdk-github/examples/tariff/internal/app/bootstrap/billing/outboxtariffevent/config.go`: the console bootstrap reads it via `LoadMaxAttempts()` (the console importing the owner's server bootstrap package for its exported `Load{Name}()` — allowed: the setting stays in one place; the server module itself is not plugged into the console).
- **`config.go`** — unexported struct with `mapstructure`/`json` tags, `load{Name}Config()` via `config.InitConfig`; a setting other modules take is exposed by the owner as exported `Load{Name}() ({type}, error)` (`outboxtariffevent.LoadMaxAttempts()`), the struct stays unexported; empty required value — error, the module does not start; URLs are validated and normalized here (`../backend/architecture/service.md`, «Config»). A timeout in env is whole seconds (`*_TIMEOUT_SECONDS uint`), converted to `time.Duration` by a config method: `InitConfig` before `gosdk-core` v1.3.0 does not parse `time.Duration` from env (the value stays a string, `pkg/config/env_value.go`); with core ≥ v1.3.0 a `time.Duration` field (`5s`) works too — whole seconds stay the module's form. Reference example — `examples/tariff/internal/app/bootstrap/billing/tariff/config.go`.
- **Chain**: `DB Client → Repository (infra) → Service (domain) → Handler (entrypoint) → Routes`.
- **Path**: `bootstrap/{module}/` or `bootstrap/{domain}/{module}/` — by need for grouping.
- **Startup config check** — `bootstrap/system/environment/` (`../backend/architecture/service.md`, «Startup config check»), the check itself — in the `environment` module's `config.go`, to `pkg/` when a second consumer appears («pkg/ — shared code without a domain»); stub adapters of external systems — `internal/infrastructure/stub/{provider}/`, chosen by env in the bootstrap of the port's module. An integration switched off by config (a regular mode, not a stand stub) — a «disabled» adapter of the same port next to the real one (`internal/infrastructure/{kind}/{provider}/disabled_*.go`): it answers with the port's «unavailable» error, the bootstrap picks it by config, the startup check does not require the integration's settings then.

### pkg/ — shared code without a domain
- **What**: domain-agnostic code needed in several places (`core/style.md`, «Technical mechanics — as a component»): format conversion (section «Tests», helper row), entry point helpers of one transport (401/503 response, file serving, middleware without business logic — `pkg/signature`, `pkg/requestbody` of the reference example), domain-neutral port implementations (clock, id generator, secret hash).
- **Dependencies**: standard library, transport (gin) and SDK packages without a domain (`response.*`, `gosdk-core/pkg/constants`, `http-core/pkg/constants` …) — allowed; `internal/**` — not, including `internal/common` (depguard `pkg-no-internal`). Needs a domain type — it belongs to that domain's layer; middleware with a domain service — `entrypoints/{context}/http/middleware/` («Middleware» above).
- **Path**: `pkg/{thing}/{thing}.go`, test next to it.

---

<a id="paths"></a>
## Directory structure

```
internal/
├── app/
│   ├── app.go                              ← RegisterAndInitKernels + RegisterAndInitModules
│   ├── kernel/{name}/                      ← own kernel, if SDK kernels lack the needed one (usually not)
│   └── bootstrap/
│       └── {module}/                       ← module only, if no domain is needed
│           ├── module.go                   ← or {domain}/{module}/ if grouping is needed
│           ├── repositories_factory.go
│           ├── services_factory.go
│           ├── workflows_factory.go        ← optional, workflow assembly only
│           ├── config.go                   ← optional: module config from env
│           ├── handlers_factory.go
│           └── consumers_factory.go        ← optional
│
├── common/                                 ← shared business glossary of two or more domains (`../backend/architecture/layers.md`): `{concept}_enum.go` (several concepts of the project — one file each), value objects, pure functions, their errors; no dependencies, I/O, DI
│
├── domains/
│   └── {domain}/
│       ├── common/                         ← shared by two or more modules of the domain (`../backend/architecture/layers.md`, «Dependencies»): `enum.go` (one package — one enum file, `conventions.md` item 13), `dto.go` (DTO of a port between the domain's modules), value objects, pure functions; imported only by the domain's modules
│       └── {module}/
│           ├── entity.go
│           ├── dto.go
│           ├── repository.go               ← data: storages and external systems as a data source
│           ├── tx_manager.go               ← optional: transaction interfaces
│           ├── modules.go                  ← optional: interfaces of sibling domain modules (O-6)
│           ├── system.go                   ← optional: Clock, IDGenerator, ChangeNotifier…
│           ├── service.go
│           ├── enum.go                     ← optional: module constants (`sdk/domain.md`)
│           ├── errors.go                   ← optional: domain sentinel errors (`ErrDefaultTariffTaken`)
│           ├── {action}_command.go         ← optional: complex change (`sdk/domain.md`)
│           ├── {action}_query.go           ← optional: complex read (`GetDefaultTariffQuery`, `sdk/domain.md`)
│           ├── {entity}_validator.go       ← optional: domain DTO invariants (O-18)
│           ├── {value}.go                  ← optional: Value Object with its own methods
│           └── {calculation}.go            ← optional: pure calculation over domain types
│
├── entrypoints/
│   └── {context}/
│       ├── http/middleware/                ← context middleware: `{purpose}.go`, functions `{Name}Middleware`
│       ├── http/{domain}/{module}/
│       │   ├── handler.go
│       │   ├── routes.go
│       │   ├── request.go
│       │   ├── response.go
│       │   └── mapper.go
│       ├── rabbit/{domain}/{module}/
│       │   ├── consumer_registry.go
│       │   └── {module}_consumer.go
│       ├── ws/{domain}/{module}/           ← WebSocket: files as for HTTP + `session.go`
│       ├── {transport}/{domain}/{module}/  ← other transport (pub/sub, page); ticker — system/ticker/
│       └── console/{domain}/{module}/      ← only {context} = system
│           └── {module}_command.go
│
├── console/                                ← console app: `app.go` (kernels, `Close`), `migrate.go` (`migrate` command)
│   └── bootstrap/{domain}/{module}/        ← console module: `module.go` (field `Console`), `commands_factory.go`, factories
│
├── migrations/
│   ├── registry.go                         ← All()
│   └── {YYYYMMDDHHMMSS}_{what_it_does}.go
│
├── infrastructure/
│   ├── postgres/{domain}/{module}/
│   │   ├── model.go
│   │   ├── repository.go
│   │   └── mapper.go
│   ├── redis/{domain}/{module}/              ← cache stores the model, the mapper builds the entity (entity state unexported)
│   │   ├── model.go
│   │   ├── repository.go
│   │   └── mapper.go
│   ├── http/{provider}/{product}/            ← external provider (kaspi/autopay, webkassa)
│   │   ├── model.go
│   │   ├── repository.go                     ← Repository (data source)
│   │   ├── notifier.go                       ← Notifier (send port; ../backend/architecture/integrations.md)
│   │   └── mapper.go
│   ├── http/{service}/{module}/              ← another microservice of ours
│   ├── rabbit/{domain}/{module}/             ← publisher: `publisher.go` (`Publisher`, `sdk/entrypoint/rabbit.md`), `publisher_definition.go`, `model.go`, `mapper.go`
│   └── {tech}/{domain}/{module}/             ← other technology: `jwt/identity/admin/verifier.go` (token verification — a domain port)
│
└── workflows/                                  ← optional, a separate layer (not inside infrastructure)
    └── {domain}/
        └── {module}/
            ├── {specific_action}_workflow.go
            ├── tx_manager.go                   ← if the workflow writes with more than one query (O-8)
            ├── repository.go                   ← optional: external system port (data) the domain lacks
            ├── system.go                       ← optional: Clock, IDGenerator, send port…
            └── dto.go
```

**Bootstrap path**: `bootstrap/{module}/` with few modules or no domain; `bootstrap/{domain}/{module}/` when grouping by domain helps navigation (not a rule). All other layers always use `{domain}/{module}/`.

---

<a id="paths-table"></a>
## Path structure

| Layer | Path |
|---|---|
| Domain | `internal/domains/{domain}/{module}/` |
| Domain Common (shared by modules of one domain) | `internal/domains/{domain}/common/` |
| Common (shared business glossary) | `internal/common/` — `{concept}_enum.go`, value objects, pure functions |
| Workflow | `internal/workflows/{domain}/{module}/` |
| Entrypoint HTTP | `internal/entrypoints/{context}/http/{domain}/{module}/` |
| Entrypoint service (health, ready, metrics) | `internal/entrypoints/system/http/{name}/` (decision G-4) |
| Prometheus collector (`prometheus.Collector` reading the DB at scrape; `Collect` has no incoming `ctx` — the root `ctx` with a timeout is created there, the generated config allows it) | `internal/entrypoints/system/prometheus/{domain}/{module}/collector.go` |
| Event counters (Prometheus) | `metrics.go` (`NewMetrics(reg)`) in the package that sees the event; the metric name — a literal there or a constant in `enum.go` (then `enum.go` is in the task's files) |
| Infrastructure implementing a technical port of `pkg/` (a call journal recorder) | `internal/infrastructure/{storage}/{area}/{name}/` — no domain module needed |
| Entrypoint RabbitMQ | `internal/entrypoints/{context}/rabbit/{domain}/{module}/` (`{context}` ≠ `internal`) |
| Entrypoint WebSocket | `internal/entrypoints/{context}/ws/{domain}/{module}/` |
| Entrypoint other transport | `internal/entrypoints/{context}/{transport}/{domain}/{module}/` |
| Entrypoint console | `internal/entrypoints/system/console/{domain}/{module}/` |
| Console: assembly and modules | `internal/console/` (`app.go`, `migrate.go`), `internal/console/bootstrap/{domain}/{module}/` |
| Migrations | `internal/migrations/` |
| Infrastructure Postgres | `internal/infrastructure/postgres/{domain}/{module}/` |
| Infrastructure Redis | `internal/infrastructure/redis/{domain}/{module}/` |
| Infrastructure HTTP (provider) | `internal/infrastructure/http/{provider}/{product}/` |
| Infrastructure HTTP (provider client: auth, headers, journal) | `internal/infrastructure/http/{provider}/client/` |
| Infrastructure HTTP (our service) | `internal/infrastructure/http/{service}/{module}/` |
| Infrastructure other technology | `internal/infrastructure/{tech}/{domain}/{module}/` |
| Bootstrap | `internal/app/bootstrap/{module}/` or `internal/app/bootstrap/{domain}/{module}/` |
| Shared code without a domain | `pkg/{thing}/` |

---

## App lifecycle

```
main()
  └── NewApp()
        ├── RegisterAndInitKernels(...)
        │     ├── PostgresKernel.Init()  → DB connection, DI registration
        │     ├── HttpKernel.Init()      → Gin router creation, DI registration
        │     └── RabbitKernel.Init()    → AMQP connection, registry registration in DI
        └── RegisterAndInitModules(...)
              └── Module.Init()
                    ├── Build the factory chain
                    ├── Register HTTP routes
                    └── Register RabbitMQ consumers
  └── RunAll()                    → Start of kernels one by one in registration order (a blocking Start — last)
  └── WaitForShutdown() error
        └── Wait for SIGINT/SIGTERM or Fail → stop hooks and kernels in reverse order; an error — os.Exit(1)
```

**Bootstrap module dependencies.** A module takes only finished things from another module, in one of two ways:
- **an object via DI** — the owner module registers a service or settings in `Init` (`di.Register(a.Container, servicesFactory.AdminService)`), the consumer module takes them in its `Init` via `di.Resolve[*admin.Service](a.Container)` and passes them to factories as arguments. The owner comes **before** the consumer in `RegisterAndInitModules` in `app.go` (`&healthcheck.Module{}, &auth.Module{}, &tariff.Module{}`), else `Resolve` fails at startup;
- **a setting value** — exported `Load{Name}()` from the owner's `config.go` (importing the owner's bootstrap package only for it).

Another module's factories, config structs and internals are not imported; no mutual dependencies (A takes from B, B from A). A module providing only services (no routes) is normal: `bootstrap/identity/auth/module.go` of the reference example. A domain module without its own bootstrap (`handbook/parking`, `outboxtariffevent` on the server) is assembled by its only consumer's factories — not «another module's internals»; a second consumer — a reason to give it its own `module.go`. Consumer reference example — `examples/tariff/internal/app/bootstrap/billing/tariff/module.go`.

---

## Cross-domain: choosing an approach

Approach selection table — `../backend/architecture/cross-domain.md`, «Choosing an approach»; a single-domain multi-step operation — a domain Command/Query (G-1, «Workflow Layer» above).

No direct dependency of a domain on another domain (O-7, `../backend/architecture/cross-domain.md`): a scenario over 2+ domains is a workflow; it takes domain repositories as interfaces, services — as a concrete type (`sdk/workflow.md`; `sdk/domain.md`, «Cross-domain dependency»).

---

<a id="registration"></a>
## Module registration

Every new module touches assembly files `app.go` and `*_factory.go` — one task of wave 3 in the plan (`approaches/process/planning.md`).

<a id="new-module"></a>
## New module checklist

**Skeleton first** — `python3 {DF}/tools/gen/gen.py module <project root> --to <domain>/<module> --name <TypeName>` (`--plural` if not `+s`; `--dry` — the list): the etalon's sample module (`billing/vatrate`, slot `structure.sample`) copied into every layer below with the names replaced, registered in `internal/app/app.go` and the migration registry (after the last line of that form; none — `NOT REGISTERED`, add by hand). In the etalon it builds and passes the stack checks as it is; in a project — `MISSING` lines name the etalon's packages it imports that the project lacks (the admin context, its middleware) — adapt them. Plan row — `planning.md#skeleton`. Then the meaning: fields, rules, the migration's columns, tests' cases, the comments (they describe VAT rates), `.golangci.yml` — `lint.py go <project> --render > .golangci.yml`. The items below — what the skeleton gives and what to add.

**Mandatory** — by the module's composition: no HTTP API — no entry point files, no operations of its own — no `service.go`, no own data — no `entity.go`:
- [ ] `domains/{domain}/{module}/entity.go`
- [ ] `domains/{domain}/{module}/repository.go`
- [ ] `domains/{domain}/{module}/service.go`
- [ ] `infrastructure/postgres/{domain}/{module}/model.go`
- [ ] `infrastructure/postgres/{domain}/{module}/repository.go`
- [ ] `infrastructure/postgres/{domain}/{module}/mapper.go`
- [ ] `entrypoints/{context}/http/{domain}/{module}/handler.go`
- [ ] `entrypoints/{context}/http/{domain}/{module}/routes.go`
- [ ] `entrypoints/{context}/http/{domain}/{module}/request.go`
- [ ] `entrypoints/{context}/http/{domain}/{module}/response.go`
- [ ] `entrypoints/{context}/http/{domain}/{module}/mapper.go`
- [ ] `app/bootstrap/{module}/repositories_factory.go`
- [ ] `app/bootstrap/{module}/services_factory.go`
- [ ] `app/bootstrap/{module}/handlers_factory.go`
- [ ] `app/bootstrap/{module}/module.go`
- [ ] Register `Module` in `internal/app/app.go` (the skeleton does it — `gen.py`; by hand only without the generator)

**Optional:**
- [ ] `domains/{domain}/{module}/{entity}_validator.go` — if there are input value checks beyond the request format (O-18); state and transition rules — entity methods in `entity.go` (`../backend/architecture/entity.md`, O-26)
- [ ] `domains/{domain}/{module}/modules.go`, `system.go` — if the module needs sibling domain modules or system dependencies (`conventions.md` item 12); transactions — `tx_manager.go`
- [ ] `infrastructure/redis/{domain}/{module}/model.go`, `repository.go`, `mapper.go`
- [ ] `infrastructure/http/{provider}/{product}/model.go` (or `http/{service}/{module}/`)
- [ ] `infrastructure/http/{provider}/{product}/repository.go`
- [ ] `infrastructure/http/{provider}/{product}/mapper.go`
- [ ] `{product}` — one port (or one area of the partner's API) per package; shared parts of the provider — `infrastructure/http/{provider}/client/` (no domain types; its types the product packages fill — `dto.go`, as in a domain module); constants of an adapter package — its `enum.go` (own paths and operations), protocol-wide ones — in `client`; operational settings — config fields (`../backend/architecture/integrations.md`, «One adapter package — one port», «Operational settings»)
- [ ] `entrypoints/{context}/rabbit/{domain}/{module}/{module}_consumer.go`
- [ ] `entrypoints/{context}/rabbit/{domain}/{module}/consumer_registry.go`
- [ ] `app/bootstrap/{module}/consumers_factory.go`

**Cross-domain Workflow:**
- [ ] `internal/workflows/{domain}/{module}/{specific_action}_workflow.go`
- [ ] `internal/workflows/{domain}/{module}/dto.go`
- [ ] `internal/workflows/{domain}/{module}/tx_manager.go` — if the workflow makes more than one modifying query (O-8); implementation `dbtransaction.NewManager*` in `repositories_factory.go`
- [ ] `internal/workflows/{domain}/{module}/repository.go`, `system.go` — if an external system port the domain lacks, or system dependencies, are needed (`sdk/workflow.md`)
- [ ] `app/bootstrap/{module}/workflows_factory.go` (not `services_factory.go`)
- [ ] Register the workflow via DI in `module.go`
- [ ] a new domain module — the project's `.golangci.yml` regenerated (`python3 {DF}/tools/lint/lint.py go <project> --render`): its depguard rule «does not know other modules» and its place in the neighbours' deny lists come from the module list, not by hand (the gate's own config is rendered on every run)

---

<a id="tests"></a>
## Tests (decision O-3)

What and how to test — `approaches/process/testing.md`; unit tests, fixtures, integration tests (build tag) — language [#tests](../go/structure.md#tests); here — the SDK service layout. Unit test dependencies — fakes by interface, assertions — `testify` (`assert`, `require`).

| What | Where | Example |
|---|---|---|
| in-memory repository fakes | next to the test; shared by several packages — `internal/testsupport/{domain}fakes/` | — |
| format conversion helper (phone, IIN, card number, money, mask) — pure functions over primitives, no domain types or dependencies | SDK first (`core/pkg/validation`: `NormalizePhoneNumber`, `CheckValidPhone`); not in SDK — `pkg/{thing}/{thing}.go`, `{thing}_test.go` next to it; called from the handler/consumer mapper and the Response mapper, not from the service or repository (`core/style.md`, «Repeated handling — one helper»). This is about format conversion; a transport `pkg/` helper (`pkg/signature` — parsing and verifying the HMAC signature of the `X-Signature` header, `examples/tariff/pkg/signature/signature.go`; `pkg/requestbody` — reading the body up to a limit and putting it back into the request, over the limit — 413, for a middleware that reads the body before the handler (a signature, the owner scope: the SDK limit acts only in `ValidateRequestBody`), `examples/tariff/pkg/requestbody/requestbody.go`) — pure functions over bytes and headers, no domain types; called by entry point middleware (`integration/http/middleware/signature_auth.go`) and Infrastructure adapters, not by the service | `duplicated-format-logic` |
| `Common` boundary test | `internal/common/boundary_test.go`: parses `internal/common/...` files (`go/parser`, no new dependencies) and fails on an import outside the standard library and `internal/common/` (`approaches/process/testing.md`); domain `Common` — the same test in `internal/domains/{domain}/common/boundary_test.go`, the package itself also allowed | — |
| e2e (whole service over HTTP) | `tests/<scenario>/` at the root | `tests/kaspi/`, `tests/halyk/` |
