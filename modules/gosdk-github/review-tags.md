# Finding tags (Go SDK): addition to the shared catalog

Tags specific to Go SDK, its libraries (gin, GORM, RabbitMQ, Redis) and organization rules. Levels, order of chain catalogs, security — `approaches/process/review-tags.md`, intro.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `interface-file-group` | [WARNING] | Dependency interface not in its file (group files in a domain module and workflow, file named after the interface in other packages); a generic term in the file name — `interface-file-generic-name` | `conventions.md` item 12 |
| `interface-file-generic-name` | [ERROR] | Interface file named with a generic hexagonal term (`ports.go`, `interfaces.go`, `dependencies.go`) — does not say what is declared; in a domain module and workflow — instead of the group file | `conventions.md` items 12, 13 |
| `constants-in-service-file` | [WARNING] | Package-level constant in a domain module's Service/Command/Query file (`service.go`, `*_service.go`, `*_command.go`, `*_query.go`) instead of the module's `enum.go` | `conventions.md` item 13 |
| `sdk-not-in-design` | [WARNING] | Code uses the SDK, but SDK source and version are not recorded in `design.md` (section "SDK") | `conventions.md` item 23 |
| `tx-bypassed-by-service` | [ERROR] | Inside an SDK transaction `fn` — a service, domain Command or repository from a struct field: they run on the pool, the write bypasses the transaction, a read sees another snapshot | `../backend/patterns/transactions.md`, "Shared"; `sdk/infra/postgres.md`, "Transactions" |
| `paginator-timeout-units` | [ERROR] | `NewGormPaginatedHelper.SetTimeout` with `time.Duration` (`10*time.Second`) instead of a number of seconds on db-core < v1.4.0: the helper multiplies by `time.Second` itself, int64 overflows, the list always returns 500 | `sdk/infra/postgres.md`, "Pagination" |
| `correlation-id-manual` | [WARNING] | A manual request id with SDK ≥ the end-to-end correlation id release: `Request-Id`/`constants.RequestIdHeaderName` in the builder headers (request-builder ≥ v1.4.0 sets `X-Correlation-Id` from `ctx` itself) or `HttpInfo.RequestId` read (http-core ≥ v1.11.0, Deprecated) — `CorrelationID(ctx)` of `core/pkg/context` | `sdk/infra/http.md`, «Correlation id» |
| `free-function-in-handler` | [WARNING] | A free function (not `New…`) in an entrypoint's `handler.go`: mapping instead of `mapper.go`, request parsing instead of `request.go`, a function over one type instead of its method | `structure.md`, «Order in a handler» |
| `validate-tag-ignored` | [ERROR] | Request field rule in a `validate` tag without `binding` — the SDK validator does not check it | `conventions.md` item 7; `sdk/entrypoint/http.md` |
| `sdk-reimplemented` | [ERROR] | Own implementation (helper, wrapper, client, middleware) of what the SDK has | `sdk/capabilities.md`; `core/style.md`, "Technical mechanics — as a component" |
| `sdk-middleware-missing` | [ERROR] | A module's route group lacks a mandatory SDK middleware (`RequestInfo`, `Logger` outside a group with secrets, `Debug`, `Sentry`, `Metrics`) | `sdk/entrypoint/http.md`, «routes.go» |
| `handler-missing-swagger` | [ERROR] | An endpoint handler without swag annotations (`@Router`, `@Success`/`@Failure`); Swagger not matching the codes — `swagger-status-mismatch` | `structure.md`, «Order in a handler»; `checklist.md` item 37 |
| `response-middleware-missing` | [ERROR] | Route group whose handlers call `response.*` lacks `FormattedResponseMiddleware` — empty response | `sdk/entrypoint/http.md` |
| `abort-without-response` | [ERROR] | Middleware or handler stops a request with an error by `c.Abort()` / `c.AbortWithStatus(4xx/5xx)` without `response.ErrorResponse`/`response.*` (`AbortWithStatus(<400)` without a body — CORS preflight — is not this) — the client gets 200 `success:true` (http-core < v1.8.0); from v1.8.0 — a 500 (bare `c.Abort()`) or the abort status with the SDK's generic body instead of the service's error | `sdk/entrypoint/http.md#middleware-abort` |
| `rabbit-own-connection` | [ERROR] | Own `amqp.Dial` connection bypassing the kernel (for a queue without a reader, etc.) | `sdk/entrypoint/rabbit.md` |
| `rabbit-manual-ack` | [ERROR] | A consumer calls `msg.Ack()`/`msg.Nack()` itself instead of returning `nil`/`error`: the outcome no longer follows the result (an error after `Ack` is not retried) | `sdk/entrypoint/rabbit.md` |
| `rabbit-wrapper-over-adapter` | [WARNING] | Second wrapper layer over a publishing adapter with no new logic | `sdk/entrypoint/rabbit.md` |
| `rabbit-topology-in-infrastructure` | [WARNING] | Topology declaration without its own consumer lives in `internal/infrastructure/rabbit/…`, not in Bootstrap next to the caller | `sdk/entrypoint/rabbit.md` |
| `gorm-tablename-missing` | [INFO] | GORM model has no `TableName()` — GORM derives the name; not a violation, confirm the table name | `sdk/infra/postgres.md`, "Pagination" |
| `redis-context-timeout-disabled` | [ERROR] | Redis client without `ContextTimeoutEnabled` — context deadline does not interrupt a read | `sdk/infra/redis.md`; `checklist.md` item 19 |
| `http-status-unchecked` | [ERROR] | `resp.Result` used without checking the response status (`IsSuccess`/`IsClientError`/`IsServerError`) | `sdk/infra/http.md` |
