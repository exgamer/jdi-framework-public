# Infrastructure layer

Path: `internal/infrastructure/{type}/…` — see the layout below.

Types: `postgres`, `redis`, `http`, other technologies (`jwt`, …)

## Layout by type (decision G-2)

**Own storage — by our domain, a foreign system — by its name.** An external system adapter describes its API, models and errors; it belongs to no domain of ours and may implement interfaces of several domains.

| What | Path | Example |
|---|---|---|
| own DB / cache | `infrastructure/{postgres,redis}/{domain}/{module}/` | `postgres/billing/tariff` |
| external provider | `infrastructure/http/{provider}/{product}/`; provider with one API — just `http/{provider}/` | `http/cityparking/pricelimits`, `http/partnerbilling/tariffs` (`examples/tariff`) |
| our other microservice | `infrastructure/http/{service}/{module}/` | `http/{service}/{module}` (not in the reference example) |
| other technology (not HTTP) | `infrastructure/{tech}/{domain}/{module}/` | `jwt/identity/admin` |

- No grouping by service type (`http/fiscalization/webkassa`) — provider directly.
- Adapter needed by two domains — each domain declares its own narrow interface, one adapter implements both.
- Go package name — provider/product name (`autopay`, `webkassa`); name clash with a domain — import alias (language [#package-names](../../go/conventions.md#package-names)).


## Rules

- Implements repository interfaces from the domain layer (an external system port — also from workflow, `workflow.md`); no own contracts
- Mapping between infra model and domain entity — only via `mapper.go`; no direct struct dependencies between layers
- The domain layer does not know the infra layer
- May use domain layer entities and constants (`entity`, `enum.go`)
- **Mapper on `nil`** — language [#mapper-nil](../../go/conventions.md#mapper-nil); in the reference example: value output — `return tariffData{}`, collection output — `patchToColumns` → `map[string]any{}`, Request into an entrypoint mapper — by value (`indexRequestToSearch(request indexRequest, …)`)
- **Repository contract** (queries only, "not found" — `nil, nil`, no `FindOrCreate`, no business decisions, timeout on every query) — shared rule `../../backend/architecture/layers.md`, «Layer rules shared by stacks». In Go: `ErrRecordNotFound` → `nil, nil`; timeout in every method — by the storage type: Postgres — `context.WithTimeout`, 10 s (`infra/postgres.md`), Redis — a short one, 2 s (`infra/redis.md`), HTTP — `SetRequestTimeout` from the module config (`infra/http.md`); batch `ON CONFLICT` — a method named by the action (`UpsertBatch`)

## File naming

| What | File |
|-----|------|
| Infra model (GORM / HTTP) | `model.go` |
| Repository implementation | `repository.go` |
| Mapping model ↔ entity | `mapper.go` |
