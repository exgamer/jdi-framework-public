# Domain layer

Path: `internal/domains/{domain}/{module}/`

Examples: `internal/domains/billing/tariff/`, `internal/domains/billing/outboxtariffevent/` (reference example `modules/gosdk-github/examples/tariff`)

## Rules

- No external dependencies — no GORM tags, no JSON tags, no HTTP; exception — the SDK page type (`pagination.Paginated`, `pagination.Pagination` of `gosdk-db-core`): the shared page contract, passed to the response without recalculation
- Errors are returned up (handling — `../checklist.md` item 20, `exceptions.md`); HTTP responses — only the entrypoint layer
- No nested packages that lose context — language [#package-names](../../go/conventions.md#package-names)
- All module DTOs — in `dto.go`; a large file is split per `../conventions.md` item 16 (`dto_create.go`, `dto_update.go`)

## File naming

| What | File |
|-----|------|
| Domain entity | `entity.go` |
| Data interfaces — storages and external systems as a data source (`Repository`, `CacheRepository`) | `repository.go` |
| Transaction interfaces (`TxManager`) | `tx_manager.go` |
| Interfaces of sibling modules of the same domain (O-6) | `modules.go` |
| Technical services without domain data — time, ID, sending events and messages, scheduling (`Clock`, `IDGenerator`, `ChangeNotifier`, publisher); disputed case — `../conventions.md` item 12 | `system.go` |
| Service | `service.go` |
| Module constants, including typed enums | `enum.go` |
| Domain sentinel errors (language [#sentinel-errors](../../go/conventions.md#sentinel-errors)) | `errors.go` |
| Operation DTOs | `dto.go` |
| Complex write business logic | `{specific_action}_command.go` |
| Complex read business logic | `{specific_action}_query.go` |

## entity.go

Money — an integer in minimal currency units (`../../backend/architecture/entity.md`, «Value Object»), not `float64`; status — own type from `enum.go`, unexported field: read — getter, change — transition methods, building from DB — `Restore*` (`../../backend/architecture/entity.md`, «State transition»). Reference example — `../examples/tariff/internal/domains/billing/tariff/entity.go`.

```go
package product

// Product Catalog product
type Product struct {
	ID   uint
	Name string
	// Price Price in minimal currency units (tiyn for KZT)
	Price      uint
	CategoryID uint
	status     Status
}

// ProductState (dto.go) Stored state — named fields, not positional values (`../../backend/architecture/entity.md`)
type ProductState struct {
	Status Status
}

// RestoreProduct Build from DB — no checks
func RestoreProduct(fields Product, state ProductState) *Product {
	fields.status = state.Status

	return &fields
}

func (p *Product) Status() Status {
	return p.status
}

// CanDeactivate Only an active product can be withdrawn from sale; the error — the refusal reason (422)
func (p *Product) CanDeactivate() error {
	if p.status != StatusActive {
		return ErrProductNotActive
	}

	return nil
}

func (p *Product) Deactivate() error {
	if err := p.CanDeactivate(); err != nil {
		return err
	}

	p.status = StatusInactive

	return nil
}
```

## dto.go

```go
package product

// Search List filter: Page ≥ 1 (0 is normalized by the entrypoint mapper), PerPage 0 → 30 (SDK pagination helper default)
type Search struct {
	ID         uint
	Name       string
	CategoryID uint
	Page       uint
	PerPage    uint
}
```

## {entity}_validator.go — input values (O-18)

Checks of DTO values without storage data (ranges, field relations); placement — `../../backend/architecture/entity.md` (O-26). Function form — by number of fields:

- **Many fields** — returns a per-field error map (`map[string]any`, empty — valid); the caller throws (all errors at once, not the first). Same for an exported validator called by a workflow (reference example — `ValidateTariff`, `ValidatePatch`).
- **One field** (unexported, called in its own module) — a ready 422 at once, not a one-key map the caller re-checks.

```go
// bad: one field — a map the caller checks and wraps again
func validateGrace(minutes uint) map[string]any {
	if minutes > MaxGraceMinutes {
		return map[string]any{"grace_minutes": "доп. время не больше суток"}
	}

	return nil
}

// good
func validateGrace(minutes uint) error {
	if minutes > MaxGraceMinutes {
		return exception.NewValidationException(map[string]any{"grace_minutes": "доп. время не больше суток"}, false)
	}

	return nil
}
```

## repository.go — interfaces only

All module storage contracts — in one `repository.go`; several storages (DB, cache, external API) — a separate interface each, same file. Transaction interfaces — `tx_manager.go` (`infra/postgres.md`), other module dependency interfaces — `modules.go` and `system.go` (`../conventions.md` item 12):

```go
package product

import (
	"context"

	"github.com/exgamer/gosdk-db-core/pkg/query/pagination"
)

type Repository interface {
	Paginated(ctx context.Context, s *Search) (*pagination.Paginated[Product], error)
	GetByID(ctx context.Context, id uint) (*Product, error)
	Create(ctx context.Context, m *Product) (*Product, error)
	Update(ctx context.Context, m *Product) error
	Delete(ctx context.Context, id uint) error
}

type CacheRepository interface {
	Set(ctx context.Context, m *Product) error
	GetByID(ctx context.Context, id uint) (*Product, error)
	Invalidate(ctx context.Context, ids ...uint) error
}
```

Method names are free (illustrative here). Record not found — `nil, nil`, not an error.

## service.go

```go
package product

import (
	"context"

	"github.com/exgamer/gosdk-db-core/pkg/query/pagination"
)

func NewService(repository Repository) *Service {
	return &Service{
		repository: repository,
	}
}

type Service struct {
	repository Repository
}

func (s *Service) GetByID(ctx context.Context, id uint) (*Product, error) {
	return s.repository.GetByID(ctx, id)
}

func (s *Service) Paginated(ctx context.Context, search *Search) (*pagination.Paginated[Product], error) {
	return s.repository.Paginated(ctx, search)
}

func (s *Service) Create(ctx context.Context, m *Product) (*Product, error) {
	return s.repository.Create(ctx, m)
}

func (s *Service) Update(ctx context.Context, m *Product) (*Product, error) {
	if err := s.repository.Update(ctx, m); err != nil {
		return nil, err
	}

	return m, nil
}
```

## enum.go — constants

All module constants, including typed enums, — in one `enum.go`, in blocks by meaning, a type next to its `const` block. A constant needed by one file may stay in it; Service, Command and Query constants — always in `enum.go`. `internal/common/` and a domain's `Common` are not modules: a file per concept (`currency_enum.go`).

Enum values — own type — language [#typed-enum](../../go/conventions.md#typed-enum); example `enum.go` (reference example — `../examples/tariff/internal/domains/billing/outboxtariffevent/enum.go`):

```go
package product

// Status Product status
type Status uint

const (
	StatusActive Status = iota + 1
	StatusInactive
	StatusDeleted
)

// RoutingKeyProductChanged Routing key of the product changed event
const RoutingKeyProductChanged = "product.changed"
```

## Command / Query — complex business logic

A service method that grows complex — move to a separate file named by a specific action, not a generic one:
- `recalculate_debt_command.go` (not `create_command.go`)
- `get_active_session_query.go` (not `get_query.go`)

**Command** — data change:

```go
// recalculate_debt_command.go
type RecalculateDebtCommand struct {
	repository      Repository
	cacheRepository CacheRepository
}

func NewRecalculateDebtCommand(repository Repository, cacheRepository CacheRepository) *RecalculateDebtCommand {
	return &RecalculateDebtCommand{repository: repository, cacheRepository: cacheRepository}
}

func (c *RecalculateDebtCommand) Exec(ctx context.Context, dto RecalculateDebtDTO) (*Tariff, error) {
	// business logic
}
```

**Query** — data read:

```go
// get_active_session_query.go
type GetActiveSessionQuery struct {
	repository      Repository
	cacheRepository CacheRepository
}

func NewGetActiveSessionQuery(repository Repository, cacheRepository CacheRepository) *GetActiveSessionQuery {
	return &GetActiveSessionQuery{repository: repository, cacheRepository: cacheRepository}
}

func (q *GetActiveSessionQuery) Exec(ctx context.Context, dto GetActiveSessionDTO) (*Session, error) {
	// logic with caching, fallback, etc.
}
```

Difference from workflow: Command/Query live inside one domain, a workflow orchestrates several domains.

Command/Query takes only repositories of **its own** domain; a foreign domain's repository or service in the constructor — tag `domain-cross-domain-access`, the scenario moves to a workflow (O-7; «Cross-domain dependency» below).

Several modules of its own domain needed — Command/Query lives in the module owning the result, gets the others via interfaces declared there (decision O-6).

A `Command` making more than one modifying query (same or different tables) — in a transaction; one query — without, except for a `FOR UPDATE`/`FOR SHARE` lock — basis: «Concurrency» in `design.md` (`../conventions.md`, rule 17; `infra/postgres.md`, «Transactions»).

## Cross-domain dependency

A domain's Service, Command/Query does not take a foreign domain — no repository, no service, no interface to a foreign service (O-7, tag `domain-cross-domain-access`). Data or a check from another domain needed — a workflow: takes domain repositories/services directly (`parkingdomain.Repository`), passes data to the domain as parameters; declares its own interface only for what domains lack (`CreateTariffTxManager`). Reference example — `examples/tariff/internal/workflows/billing/tariff/create_tariff_workflow.go`:

```go
// bad: order domain service with an interface to a foreign service
type Service struct {
	repository  Repository
	cityService CityServiceInterface
}

// good: internal/workflows/order/order/create_order_workflow.go
type CreateOrderWorkflow struct {
	cityRepository  citydomain.Repository
	orderRepository orderdomain.Repository
}
```

