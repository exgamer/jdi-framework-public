# Go SDK checklist

Hard Go SDK rules, one line each: how an item looks in Go SDK, plus rules of this stack only. How to read and marks **E**/**W**/**I** — `core/checklist.md`, intro.

## Layers and code placement

1. **E** Mandatory file — path and name per `structure.md` (`file-wrong-location`); a DTO used only inside one file may be inline in it — not one a caller from another package fills or reads (method input, filter, limits, result): that one — `dto.go`; an auxiliary file — holds nothing assigned to another file, named by its content; an interface file — not `ports.go` (`interface-file-generic-name`). **W** anything else in a file named by an abstraction (`utils.go`, `types.go`…) — `file-named-by-abstraction`. — `conventions.md` items 12, 13, 16
2. **E** DI container (`a.Container`, `gosdk-*/pkg/di`) — only in kernels, `app.go` and bootstrap `module.go`; everyone else (factories, `routes.go`, middleware) gets the dependency as an argument (`di-resolve-in-business-code`, `structure.md`, "Bootstrap / Application Layer"). — software [#deps-inward](../software/checklist.md#deps-inward)
3. **E** Shared business glossary — `internal/common/`, shared code of a domain's modules — `domains/{domain}/common/`, link between neighbouring modules — `modules.go`. — software [#module-boundary](../software/checklist.md#module-boundary)
4. **E** Handler: `binding` → mapper → service/workflow. Format rules — in the `binding` tag; SDK does not read the `validate` tag (`validate-tag-ignored`); invalid path id — 422 (`sdk/exceptions.md`); `page` — `lte=10000`, 0 or absent → 1 in the mapper, `per_page` — `lte=100` (`../backend/architecture/rest-api.md`, "Input validation"). Permission — `RequirePermissionMiddleware` on the route. `handler.go` — the `Handler`, `New…` and endpoints, no free functions: mapping — `mapper.go`, request parsing — `request.go`, a function over one type — its method (`free-function-in-handler`, `structure.md`, «Order in a handler»). — backend [#thin-entry](../backend/checklist.md#thin-entry), backend [#input-format](../backend/checklist.md#input-format); `conventions.md` item 7
4a. **E** PATCH — DTO `Patch` (reference example — `tariff` `Update`); fields are pointers — language [#patch-pointers](../go/checklist.md#patch-pointers). — backend [#put-full](../backend/checklist.md#put-full)
4c. **E** Route with a body — the body middleware on the route, without the owner scope (`RequireJSONBodyMiddleware`): JSON only, otherwise 415 (`request-body-not-strict`); the size limit (larger — 413) — `ValidateRequestBody` at http-core ≥ v1.11.0, older — the middleware (`missing-body-limit`); one object — `ValidateRequestBody` at http-core ≥ v1.9.0, older — the middleware too; the scope middleware — only where the owner id comes in the request; limit — only on requests with a body — language [#body-limit](../go/checklist.md#body-limit) (reference example — `pkg/requestbody`). — `structure.md`, "Entrypoint Layer"; `../backend/architecture/layers.md`, "Record ownership by scope — two cases"
4d. **E** Middleware or a handler stops a request with an error only through an error response: `response.ErrorResponse(c, err)` (or another `response.*` error helper — it aborts the request itself), then `return`; `c.Abort()` / `c.AbortWithStatus(4xx/5xx)` without a response — the `success:true` body before http-core v1.8.0; from v1.8.0 — the SDK's generic error body instead of the service's error, a bare `c.Abort()` — 500. `c.AbortWithStatus(<400)` without a body (CORS preflight 204) — allowed (`abort-without-response`, `sdk/entrypoint/http.md#middleware-abort`).
5. → language: [#mapper-nil](../go/checklist.md#mapper-nil)
5a. **W** DTO input values — `{entity}_validator.go` (O-18; many fields — error map, one field — 422 at once, `sdk/domain.md`); transitions — entity methods (`CanArchive()`/`Archive()`). — backend [#invariants](../backend/checklist.md#invariants)
5b. **E** New entity: built from DB — `Restore*`; unexported state field, getter — language [#state-field](../go/checklist.md#state-field). — backend [#state-transitions](../backend/checklist.md#state-transitions)
6. **E** Repositories — in `internal/infrastructure`; outgoing HTTP — only `gosdk-http-request-builder` (`sdk-reimplemented`); "not found" — `nil, nil`. — backend [#storage-via-repo](../backend/checklist.md#storage-via-repo); `conventions.md` items 4, 5
7. **W** Dependency interface — not inline in a service, workflow or adapter file (`interface-file-group`): in a domain module and workflow — in its group's file (`repository.go`, `tx_manager.go`, `modules.go`, `system.go`; workflow has no `modules.go`), outside them — in a file named after the interface. Interface at the consumer, constructor returns a concrete type — language [#consumer-interface](../go/checklist.md#consumer-interface). — `conventions.md` items 10–12
8. **E** Workflow is assembled in `workflows_factory.go` (`file-wrong-location`), file `{action}_workflow.go`, method `Exec`; it writes no table queries. **W** Its own port to an external system — only if the domain lacks one (`workflow-duplicates-domain-port`). — backend [#domain-boundary](../backend/checklist.md#domain-boundary); `sdk/workflow.md`
9. **E** Partial update — DTO `Patch` + mapper in infra, not `map[string]any` with columns (`write-array-instead-of-dto`). — backend [#no-column-maps](../backend/checklist.md#no-column-maps)
10. **W** Package constants and enums — one `enum.go` of the package (domain, workflow, infrastructure), not in `service.go`, `*_command.go`, `dto.go`, `entity.go`, a validator, `repository.go`, `mapper.go` (`constants-in-service-file`); operational settings (page size, concurrency) — config fields; a free function over one domain type — its method (`../go/conventions.md` item 17), whether or not repetition in the domain is allowed (O-25 does not cover it); DTO — item 1, interfaces — item 7; `Params` for 4+ arguments — in `dto.go` (not counted: `ctx`, test `t`/`b`/`f` and route `SetRoutes`). — core [#too-many-params](../../core/checklist.md#too-many-params); `conventions.md` item 13
48. **W** Filters — in the same repository method, in the `Paginated` closure (`query-split-into-pieces`). — backend [#repo-query-visible](../backend/checklist.md#repo-query-visible); `conventions.md` item 15a
49. **E** No manual `client.Transaction` in a repository; order and `txManager.Exec` — in service/Command/workflow. — backend [#repo-one-query](../backend/checklist.md#repo-one-query); `conventions.md` item 15b

## SDK

11. **E** Call checked against `sdk/reference/github/` (the project's version); not in the reference — not in the SDK. — core [#reuse-sdk](../../core/checklist.md#reuse-sdk); `sdk/capabilities.md`
12. **W** SDK source and version recorded in `design.md` ("SDK"): from `go.mod`; for a new project — the user's answer. — `conventions.md` item 23 (O-4)
13. **E** Shared component — SDK or project `pkg/`; if it exists — reuse. **W** None ready, mechanics repeated in two places of its kind or more — component in `pkg/`. **I** Mechanics inline in one place — also a component. — core [#infra-once](../../core/checklist.md#infra-once); `conventions.md` item 22 Values the SDK already loads (`BaseConfig`: environment, log level, app name) — from DI (`di.GetBaseConfig`), not a second `os.Getenv` (`sdk-reimplemented`).

## Transactions

14. **E** Transaction — `txManager.Exec`. — backend [#tx-one](../backend/checklist.md#tx-one)
15. **E** Reading your own record inside `fn` — allowed, via repositories from the arguments (`sdk/infra/postgres.md`, "Transactions"; reference example — `SetDefaultTariffCommand`). — backend [#tx-check-before](../backend/checklist.md#tx-check-before)
16. **E** Inside `fn` — only repositories from the arguments. — backend [#tx-repos-only](../backend/checklist.md#tx-repos-only); `sdk/infra/postgres.md`
17. **E** No HTTP, publishing, `sleep` in `fn`. — backend [#tx-no-side-effects](../backend/checklist.md#tx-no-side-effects)

## Context, errors, concurrency

18. **E** `ctx` passed down the chain, not in a struct field — language [#ctx-first](../go/checklist.md#ctx-first), [#ctx-not-stored](../go/checklist.md#ctx-not-stored); ctx is stored only in a WebSocket session (`structure.md`, "Entrypoint Layer"). — `conventions.md` items 1, 2
19. **E** DB/Redis query timeout — `context.WithTimeout` (`query-without-timeout`) (built into the SDK paginator and transaction; paginator `SetTimeout` before db-core v1.4.0 takes seconds, `paginator-timeout-units`); Redis — with `REDIS_CONTEXT_TIMEOUT_ENABLED` on (redis-core ≥ v1.3.0 — by default, older — `=true`) and the flag checked at startup (`redis-context-timeout-disabled`, `sdk/infra/redis.md`). — backend [#performance](../backend/checklist.md#performance)
20. **E** Business error — SDK `AppException` (`sdk/exceptions.md`); `_ =` and `%w` wrapping with ID — language [#error-not-dropped](../go/checklist.md#error-not-dropped), [#error-wrap](../go/checklist.md#error-wrap). — core [#errors-not-ignored](../../core/checklist.md#errors-not-ignored); `conventions.md` item 8
21. **W** Tracker — `errorreporter.CaptureSoft/CaptureError/Capture`, not only a log (`error-not-reported`); healthcheck probe — `logger.Warning`; each 5xx branch through a project response wrapper that does not report — `errorreporter` in the same branch. — core [#errors-reported](../../core/checklist.md#errors-reported); `conventions.md` item 19
21a. **E** <a id="console-failure"></a>Command or cron failure — `return err` from `RunE` (`console-failure-not-reported`) (SDK `ConsoleKernel` sends it to `errorreporter`); a failure after which the command continues (batch element) — `errorreporter.CaptureSoft/CaptureError`. — core [#errors-reported](../../core/checklist.md#errors-reported); `conventions.md` item 19
22. → language: [#panic-startup](../go/checklist.md#panic-startup)
23. **E** `go` — in workflow/entrypoint, not in a service (`hidden-async-in-service`); goroutine error and panic — to `errorreporter` (exceptions in an adapter: a timeout goroutine around an SDK call without `ctx`, error and panic returned to the caller; a bounded fan-out waited for before the method returns — a fixed pool, `ctx` passed, a panic recovered to `errorreporter`, results written by index; both — exceptions to language [#goroutine-lifecycle](../go/conventions.md#goroutine-lifecycle), to the place and to the tracker); lifecycle — language [#goroutine-lifecycle](../go/checklist.md#goroutine-lifecycle). — backend [#async-lifecycle](../backend/checklist.md#async-lifecycle); `conventions.md` item 18
23a. **E** RabbitMQ topology — at startup via the SDK; deserialization error and other permanent ones — to the tracker and ACK (`nil`), transient — `error` (retry), by the `Consume` result, no `msg.Ack()` (`rabbit-manual-ack`). — backend [#consumer](../backend/checklist.md#consumer); `sdk/entrypoint/rabbit.md`
25. **E** Unique index — catch `23505` in the repository → 422 (FK violation `23503` — same), code parsing — one helper per service; shared state — no data race — language [#data-race](../go/checklist.md#data-race). — backend [#concurrency](../backend/checklist.md#concurrency)
26a. **W** List: `request.go` field → `Search` field (mapper) → `Where` and explicit `Order(…, id)` in the `Paginated` closure; client sorting — `oneof` of allowed fields in `binding`, in `Order` — by whitelist, not a string from the request. — backend [#list-contract](../backend/checklist.md#list-contract); `sdk/infra/postgres.md`, "Pagination"

## Security

28. **E** Scope — a type with explicit `All` (`{Owner}Scope`), not `[]uint` with `nil` (`scope-param-defaults-unrestricted`); owner id from the request — 403 in middleware (on routes with a body — strict body). — backend [#owner-scope](../backend/checklist.md#owner-scope); `conventions.md` item 7a; `security.md`
31. **E** Technical SDK error as text in `message` — **W** (`internal-details-leak`), how to fix — developer's choice. — backend [#injection-input](../backend/checklist.md#injection-input); `security.md`, `sdk/exceptions.md`
31a. **E** backend [#cross-scope-input](../backend/checklist.md#cross-scope-input); signs in Go — `security.md`.

## Formatting

33. → language: [#gofmt-imports](../go/checklist.md#gofmt-imports)
34. → language: [#naming](../go/checklist.md#naming)
35. **W** Blank line before `return` (except the first line of a block; `missing-blank-before-return`) and between logical blocks; a builder of 3+ calls — one call per line. — `style.md`
36. **W** Doc comment on public types and entity/model fields — only if it adds meaning to the name; an entity (`entity.go`) and a model (`model.go`) — always, with a description of the structure; description language — slot `org.language` (no slot — `core/style.md`, "Language"); format — language [#doc-comment](../go/checklist.md#doc-comment). — core [#comments-text](../../core/checklist.md#comments-text)
37. **W** Swagger (`swag`) regenerated when routes/DTOs change. — backend [#swagger-codes](../backend/checklist.md#swagger-codes); `sdk/entrypoint/http.md`
52. **E** Output — SDK logger; the ban is checked by the reference example's `forbidigo` — language [#no-print](../go/checklist.md#no-print). — core [#no-debug-output](../../core/checklist.md#no-debug-output)
47. **W** `ctx` of an SDK transaction `fn` — not shadowing; `if err :=` — language [#if-err-idiom](../go/checklist.md#if-err-idiom). — core [#readable](../../core/checklist.md#readable); `style.md`
45. → language: [#no-else](../go/checklist.md#no-else)
46. **W** Formatting values — SDK first (`validation.NormalizePhoneNumber`…), then `pkg/`. — core [#format-once](../../core/checklist.md#format-once); `structure.md`

## Tests and checks

38. **E** Fakes — `testsupport/*fakes`, transaction fake — `txfakes`; unit test next to the code — language [#unit-tests](../go/checklist.md#unit-tests). — core [#unit-tests](../../core/checklist.md#unit-tests); `structure.md`, "Tests"
39. → language: [#verify](../go/checklist.md#verify)
50. → language: [#check-silenced](../go/checklist.md#check-silenced)
40. **E** New status/enum value — in every `switch`/`map`/swagger `enums`. — core [#impact](../../core/checklist.md#impact)
