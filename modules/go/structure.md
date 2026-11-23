# Go structure

Go project layout without SDK: layers in packages, paths, manual wiring in `cmd/`, non-domain code in `pkg/`, package and test layout. With an SDK the layout slots (`structure.*`) come from the SDK module (`replace` assembly, `core/contract.md`); sections "Packages" and "Tests" (language-dictated) hold with an SDK too. Layers, dependency directions, responsibilities — `../backend/architecture/layers.md`; here — their Go form. Reference example — `examples/tariff`.

---

<a id="layers"></a>
## Layers and dependencies

A layer is a directory under `internal/`, a package import is a dependency. Directions — `../backend/architecture/layers.md`, "Dependency direction"; in Go:

| Package | Imports | Does not import |
|---|---|---|
| `internal/domains/{domain}/{module}` | standard library, `internal/common`, `pkg/apperror` | other domains and sibling modules of its domain, `internal/workflows`, `internal/infrastructure`, `internal/entrypoints`, DB drivers, `net/http` |
| `internal/workflows/{domain}/{module}` | domains (repositories, services, Command), `internal/common`, `pkg/apperror` | other workflows, infrastructure, entry points |
| `internal/infrastructure/{tech}/…` | its domain (entities, sentinel errors), `pkg/`, drivers | entry points, workflow (a workflow port is implemented implicitly, without import) |
| `internal/entrypoints/{context}/…` | domains, workflow, `pkg/` | infrastructure, `cmd/` |
| `internal/common` | only the standard library without I/O and `common` itself | everything else (boundary test — reference example's `internal/common/boundary_test.go`) |
| `pkg/{thing}` | standard library, external modules, other `pkg/` packages | `internal/**`, including `internal/common` |
| `cmd/{binary}` | everything: this is wiring | — |

Checked by `depguard` (`lint/RULES.md`); `cmd/` — `main` packages, the compiler does not import them. The interface is declared by the consumer (`conventions.md` item 7): the domain — ports of its repositories and transaction, the entry point and middleware — interfaces of the services they call; constructors return the concrete type.

---

<a id="layer-contents"></a>
## What each layer holds

- **Domain** `internal/domains/{domain}/{module}/` — `entity.go` (entity without JSON and DB tags, unexported state, `New{Entity}` and `Restore{Entity}`), `dto.go` (filter, scope `{Owner}Scope{All, IDs}`, patch with pointers), `repository.go` (interfaces of repositories and external system ports; "not found" — `nil, nil`), `service.go`, `{action}_command.go`, `{action}_query.go`, `{entity}_validator.go`, `errors.go` (sentinel errors), `enum.go`, `tx_manager.go` (transaction interface), `modules.go` (interfaces of sibling modules of the domain it calls), `{value}.go` (Value Object with its own methods, `../backend/architecture/entity.md`, «Value Object»), `{calculation}.go` (pure calculation over domain types, no I/O). An error the client sees is a sentinel of a `pkg/apperror` kind (`apperror.NotFound`, `apperror.Unprocessable`, `apperror.Validation`); the HTTP code is chosen only in `httpresponse.Failure`, the domain does not know HTTP.
- **Workflow** `internal/workflows/{domain}/{module}/` — `{action}_workflow.go` with method `Exec`, `dto.go` (input parameters); `tx_manager.go` when the workflow writes more than once. Only when the scenario involves two or more domains (`../backend/architecture/layers.md`, "How to choose").
- **Infrastructure** `internal/infrastructure/{tech}/…` — `model.go` (unexported storage row or external service DTO), `mapper.go` (model ↔ entity, nil-check), `repository.go` (whole SQL in the method via `pkg/sqldb`; an external service client — only endpoints and DTOs over `pkg/httpclient`), `tx_manager.go` (implementation of the domain transaction interface over `sqldb.RunInTx`), adapter per port role (`verifier.go`, `notifier.go`). An external system serving ports of several domains — its client without domain types in `internal/infrastructure/{tech}/{system}/client/`, each port's adapter in `internal/infrastructure/{tech}/{domain}/{module}/` over it (`../backend/architecture/integrations.md#adapter-per-port`).
- **Entry point** `internal/entrypoints/{context}/http/{domain}/{module}/` — `handler.go` (thin: parse → format → mapper → one call → response via `httpresponse.Writer`), `routes.go` (`SetRoutes(mux, handler, …)`: Go 1.22+ pattern `"GET /admin/v1/tariffs/{id}"`, route middleware via `httpchain.Wrap`), `request.go` (request DTO and format validation), `response.go` (response DTO and types for documentation), `mapper.go`, `services.go` (interfaces of called services). Context middleware — `internal/entrypoints/{context}/http/middleware/{purpose}.go`, function `{Name}Middleware`, value in `ctx` — `With{X}`/`{X}FromContext` of the middleware package (`AdminFromContext`); the domain does not read `ctx` — the value comes as a parameter, no `context.go` in the domain. Service routes (health) — context `system`: `internal/entrypoints/system/http/healthcheck/`. A background loop in the process — `internal/entrypoints/system/ticker/{domain}/{module}/{what}_ticker.go` (one loop per file; a failed pass logged, the loop goes on). A subcommand of the same binary — `internal/entrypoints/system/console/{domain}/{module}/{action}_command.go`; `cmd/{binary}/main.go` picks it by argument. <a id="shared-response"></a>The same response types in two entry point packages — a copy per package; exact-JSON tests of both keep them equal; no «shared component?» stop. A shared package `internal/entrypoints/{context}/http/common/` — from the third use.
- **Migrations** `internal/migrations/` — `sql/{YYYYMMDDHHMMSS}_{what_it_does}.up.sql` and `.down.sql` in `embed`, applied by own code on `database/sql` (`migrations.go`: lock against parallel runs, migration and its mark — in one transaction).
- **Shared test code** `internal/testsupport/{name}/` — setup needed by tests of several packages (integration test DB); files — with the build tag of the tests that need them.

<a id="pkg"></a>
### `pkg/` — technical mechanics without a domain

An environment task — start, read config, connect, send, parse input, retry, log, map an error — is written once as a component in `pkg/{thing}/` (`core/style.md`, "Technical mechanics — as a component"); the call site holds only its own: endpoint and DTO, SQL and row scanning, wiring. A component holds only what call sites use, no future generalizations; no business logic in `pkg/`. A component implementing a domain port goes to `internal/infrastructure/`, not `pkg/`. A project's `internal/pkg/` — the same role inside `internal`: imports its siblings in `internal/pkg/`, not the layers.

| Task | Reference example package |
|---|---|
| config from env: required, defaults, URL, durations, all errors at once | `config` |
| JSON `slog` log with service and request ID from `ctx` | `logger` |
| error tracker (implementation — the project's or organization's; consumers declare the interface) | `errorreport` |
| HTTP server with timeouts and graceful shutdown | `httpserver` |
| DB pool, query with timeout, transaction | `sqldb` |
| external HTTP service client: base URL, timeout, request ID, GET retry, typed errors | `httpclient` |
| client-facing error with a kind | `apperror` |
| response format; error → HTTP code | `httpresponse` |
| id and pagination from the request; body with a limit and strict JSON | `httprequest`, `requestbody` |
| request ID, log and panic, metrics, response status for them, router 404/405, security headers, middleware chain | `requestid`, `httplog`, `httpmetrics`, `httpstatus`, `httpmux`, `secureheaders`, `httpchain` |
| build version | `buildinfo` |

Path — `pkg/{thing}/{thing}.go`, test alongside. Needs a domain type — the code belongs to the domain layer, not `pkg/`.

<a id="cmd"></a>
### `cmd/` — manual wiring

Each binary — `cmd/{binary}/` (`cmd/server`, `cmd/migrate`), package `main`, wiring only; startup mechanics — in `pkg/`. No `internal/app/` and no DI container: dependencies via constructors in one place.

- `main.go` — short: logger → `run()`: signal context (`signal.NotifyContext`) → config → DB pool → version to log → routes → `httpserver.Run`. Startup error — to the log and exit code 1; `context.Background()` — only here and in tests.
- `config.go` — the binary's settings struct and `loadConfig(getenv)` via `pkg/config`; a required setting without a value — the service does not start.
- `routes.go` — wiring down the chain: repositories → services, Command, workflow → handlers → modules' `SetRoutes` on one `http.ServeMux` → shared middleware (`requestid`, `secureheaders`, log, metrics) around `httpmux.Wrap(mux)`. A new module — lines here.
- `bridges.go` — links between sibling modules of one domain: a sibling's service passed as the caller's `modules.go` interface; a small adapter type when signatures differ. A module does not import its sibling.
- Background loops and subcommands — started here (`main.go`), next to the server.
- Console tasks — a task over the service's own wiring, picked by argument — a subcommand (`system/console`, «Entry point»); a task run apart from the service, before its start or as a separate deploy job (migrations) — own binary `cmd/{name}`; failure — to the tracker and exit code 1.

---

<a id="paths"></a>
## Path layout

```
cmd/
├── server/                 ← main.go, config.go, routes.go
└── migrate/                ← main.go
api/                        ← swagger.json, swagger.yaml (generated by swag), api.go (schema embed)
internal/
├── common/                 ← {concept}_enum.go: shared glossary of two or more domains
├── domains/{domain}/{module}/
├── workflows/{domain}/{module}/
├── infrastructure/
│   ├── postgres/{domain}/{module}/
│   ├── http/{provider}/{product}/      ← external service (cityparking/pricelimits)
│   └── {tech}/{domain}/{module}/       ← jwt/identity/admin
├── entrypoints/
│   ├── {context}/http/middleware/
│   ├── {context}/http/{domain}/{module}/
│   ├── system/http/healthcheck/
│   └── system/{ticker,console}/{domain}/{module}/
├── migrations/             ← migrations.go, sql/*.up.sql, sql/*.down.sql
└── testsupport/{name}/
pkg/{thing}/
```

<a id="paths-table"></a>

| What | Path |
|---|---|
| Domain | `internal/domains/{domain}/{module}/` |
| Shared by modules of one domain | `internal/domains/{domain}/common/` |
| Shared business glossary | `internal/common/` |
| Workflow | `internal/workflows/{domain}/{module}/` |
| DB repository | `internal/infrastructure/postgres/{domain}/{module}/` |
| External service client | `internal/infrastructure/http/{provider}/{product}/` |
| Client of a system serving several domains | `internal/infrastructure/{tech}/{system}/client/` |
| Adapter of another technology | `internal/infrastructure/{tech}/{domain}/{module}/` |
| HTTP handler | `internal/entrypoints/{context}/http/{domain}/{module}/` |
| Context middleware | `internal/entrypoints/{context}/http/middleware/` |
| Health, ready | `internal/entrypoints/system/http/healthcheck/` |
| Background loop | `internal/entrypoints/system/ticker/{domain}/{module}/` |
| Subcommand of the binary | `internal/entrypoints/system/console/{domain}/{module}/` |
| Migrations | `internal/migrations/` |
| Shared test code | `internal/testsupport/{name}/` |
| Mechanics without a domain | `pkg/{thing}/` |
| Binary wiring | `cmd/{binary}/` |
| API documentation | `api/` |

`{context}` — the API audience (`admin`, `client`, `integration`; service — `system`), not `internal`: an `internal` directory would close the package from `cmd/` ([#internal-dir](#internal-dir)).

---

<a id="new-module"></a>
## New module

**Required:**
- [ ] `internal/domains/{domain}/{module}/entity.go`, `repository.go`, `service.go`; `errors.go` — sentinel errors of a `pkg/apperror` kind
- [ ] `internal/infrastructure/postgres/{domain}/{module}/model.go`, `mapper.go`, `repository.go`
- [ ] `internal/entrypoints/{context}/http/{domain}/{module}/handler.go`, `routes.go`, `request.go`, `response.go`, `mapper.go`, `services.go`
- [ ] <a id="swag"></a>swag annotations on handlers, regenerate `api/` — with a `swag` release that parses the `go` version of `go.mod` (`go run github.com/swaggo/swag/cmd/swag@<version> init …`, flags — the project README or the reference example's); the generator fails on the project — `api/` not edited by hand, in the result "Swagger not regenerated: <error>", the reviewer checks the annotations against neighbouring handlers
- [ ] module wiring and `SetRoutes` in `cmd/server/routes.go`; a new setting — in `cmd/server/config.go` and `.env.example`
- [ ] migration `internal/migrations/sql/{version}_{what_it_does}.up.sql` and `.down.sql` if the schema changes

**As needed:**
- [ ] `dto.go`, `{entity}_validator.go`, `{action}_command.go`, `{action}_query.go`, `enum.go`, `modules.go`, `{value}.go`, `{calculation}.go` in the domain
- [ ] `tx_manager.go` in the domain (interface) and in `internal/infrastructure/postgres/{domain}/{module}/` (implementation) — more than one modifying query in the scenario
- [ ] `internal/infrastructure/http/{provider}/{product}/` — external service over `pkg/httpclient`
- [ ] `internal/workflows/{domain}/{module}/{action}_workflow.go`, `dto.go` — a scenario of two or more domains
- [ ] a new `pkg/{thing}/` component — only for mechanics not yet in `pkg/`

---

<a id="packages"></a>
## Packages

- <a id="internal-dir"></a>An `internal/` directory in the path closes the package: only code under the parent of that `internal/` may import it (`a/b/internal/c` — only from `a/b/…`), else the compiler rejects it. So `internal` deeper in the tree (`…/entrypoints/internal/…`) closes everything under it from neighbors; code needed outside the parent — not under `internal/`.
- Interface implementation is implicit: the provider does not import the package declaring the interface (`conventions.md` item 7).

---

<a id="tests"></a>
## Tests

What and how to test — `approaches/process/testing.md`; here — where it lives.

| What | Where | Example |
|---|---|---|
| unit | next to the code: `{file}_test.go` | `tariff/service_test.go` next to `tariff/service.go` |
| fakes of one package | `{name}_test.go` in the same package | reference example's `domains/billing/tariff/fake_repository_test.go` |
| fixtures | `testdata/` next to the test (`go` does not build it) | `jwt/testdata/` |
| integration (live DB, cache, broker) | next to the code, with `//go:build integration` on the first line | run: `selfcheck.py … --integration` (by hand — `go test -tags integration` on the package) |

<a id="integration-tag"></a>An integration test without a build tag — `integration-test-without-build-tag` (`go test ./...` fails without running infrastructure).

<a id="integration-parallel"></a>Integration packages run one at a time (`-p 1`: one test DB for all) — the default. Full runs got slow (the selfcheck line «checks slow down») — a task to run packages in parallel on DB copies: the test harness (`internal/testsupport/`) migrates the schema once into a template DB (`<db>_tpl`, recreated when the migration registry hash changes), each package gets its own `CREATE DATABASE … TEMPLATE <db>_tpl` and drops it after (also after a panic), Redis — its own DB number per package (pub/sub channels are shared by all DB numbers: a bus test — its own channel name); then `-p` by the machine slots in `verify.commands` and `selfcheck.integration_p` of `.jdi/settings.json` for `selfcheck.py --integration` (packages at once; default 1). Without such a harness `-p` above 1 on one DB — tests break each other. Shared limits (`shared-test-resource-exhaustion`): `-p` × parallel stages (`/jdi-parallel`, CI jobs on the same server) × connections per package ≤ the server's `max_connections` (Postgres — the pool size of the harness; measure the peak by `pg_stat_activity` at the chosen `-p`), one number of parallelism for the selfcheck, the `Makefile` and CI; `-timeout` (`selfcheck.integration_timeout`) below the part limit (`selfcheck.part_timeout`) — a hung package gives Go's goroutine dump, not a killed part.
