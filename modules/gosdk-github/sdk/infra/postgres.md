# Postgres / GORM

Packages (paths as in the reference example's `go.mod`):
- `github.com/exgamer/gosdk-postgres-core`
- `github.com/exgamer/gosdk-db-core/pkg/query/helpers`
- `github.com/exgamer/gosdk-db-core/pkg/query/pagination`

## Rules

- Every DB query has a timeout: `ctx, cancel := context.WithTimeout(ctx, 10*time.Second); defer cancel()`; exception — `NewGormPaginatedHelper` (timeout built in, no wrapping; own — `SetTimeout(n)`, «Pagination»)
- `ErrRecordNotFound` → return `nil, nil`, not an error
- Value conversions of query arguments (a zero value as `NULL`, a typed enum as its stored value, a list of enum values) — one helper in the project's shared package (`pkg/`, planning.md «Shared technique»), not a copy per adapter; a list of small integers goes as `[]int16`/`[]int32`/`[]int64`, never `[]uint8`: the driver sends `[]uint8` (= `[]byte`) as `bytea`, and `status IN (...)`/`= ANY(...)` stops matching
- model — unexported — language [#unexported-by-default](../../../go/conventions.md#unexported-by-default)
- standard Create/Update methods always via the model
- pagination — NewGormPaginatedHelper
- missing `TableName()` on a GORM model — **not an error**: GORM derives the name (snake_case + plural, `City` → `cities`); tag `gorm-tablename-missing` (note that GORM uses the automatic table name)

## Model

```go
type product struct {
	ID         uint   `gorm:"column:id;primaryKey;autoIncrement"`
	Name       string `gorm:"column:name"`
	Price      uint   `gorm:"column:price"`
	CategoryID uint   `gorm:"column:category_id"`
	Status     uint   `gorm:"column:status"`
}

func (product) TableName() string {
	return "schema.products"
}
```

## Mapper

Mapper is mandatory. Function names with one model — `modelToEntity`/`entityToModel`; several models — by meaning.

```go
func modelToEntity(m *product) *domain.Product {
	if m == nil {
		return nil
	}

	return domain.RestoreProduct(domain.Product{
		ID:         m.ID,
		Name:       m.Name,
		Price:      m.Price,
		CategoryID: m.CategoryID,
	}, domain.ProductState{Status: domain.Status(m.Status)})
}

func entityToModel(e *domain.Product) *product {
	if e == nil {
		return nil
	}

	return &product{
		ID:         e.ID,
		Name:       e.Name,
		Price:      e.Price,
		CategoryID: e.CategoryID,
		Status:     uint(e.Status()),
	}
}
```

Reference example — `../../examples/tariff/internal/infrastructure/postgres/billing/tariff/mapper.go`.

## Repository

Driver error — wrapped with the ID (`fmt.Errorf("… (product_id=%d): %w", …)`, `../../checklist.md` item 20). Reference example — `../../examples/tariff/internal/infrastructure/postgres/billing/tariff/repository.go`.

```go
func NewRepository(client *gorm.DB) *Repository {
	return &Repository{
		client: client,
	}
}

type Repository struct {
	client *gorm.DB
}

func (r *Repository) GetByID(ctx context.Context, id uint) (*domain.Product, error) {
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()

	var m product
	result := r.client.WithContext(ctx).
		Where("id = ?", id).
		Where("deleted_at IS NULL").
		First(&m)

	if errors.Is(result.Error, gorm.ErrRecordNotFound) {
		return nil, nil
	}

	if result.Error != nil {
		return nil, fmt.Errorf("get product failed (product_id=%d): %w", id, result.Error)
	}

	return modelToEntity(&m), nil
}

func (r *Repository) Create(ctx context.Context, e *domain.Product) (*domain.Product, error) {
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()

	m := entityToModel(e)

	if err := r.client.WithContext(ctx).Create(m).Error; err != nil {
		return nil, fmt.Errorf("create product failed (category_id=%d): %w", e.CategoryID, err)
	}

	return modelToEntity(m), nil
}
```

## Transactions

Workflow, Command, Service alike: when the scenario makes more than one modifying query (same or different tables); one modifying query — no transaction, except for a `FOR UPDATE`/`FOR SHARE` lock — basis: «Concurrency» in `design.md` (O-8, `../../../backend/patterns/transactions.md`, `../../conventions.md` item 17). SDK transaction manager `gosdk-db-core/pkg/transaction` (`Manager`, `Manager2` … `Manager5` — by the number of repositories in one transaction).

- **Domain/workflow** declares a narrow `TxManager` interface in a separate file `tx_manager.go` — only the `Exec` signature, no gorm.
- **Bootstrap** (`repositories_factory.go`) builds the implementation via `dbtransaction.NewManager*`, passing repository constructors built on `tx`.
- Repositories unchanged: the same `NewRepository(db)` gets `tx` instead of the pool.
- Default transaction timeout 10s, overridden by `.WithTimeout(...)`.
- **The transaction travels in `ctx`** (db-core ≥ v1.4.0): a nested `Exec` with the outer `fn`'s `ctx` on the same connection is a SAVEPOINT of the outer transaction — rolled back with it; an independent commit (a journal kept on rollback) — `Exec(transaction.WithoutTransaction(ctx), …)` (deadlock risk with the outer one); code that has `ctx` but not a repository from `Exec` — `transaction.FromContext(ctx, client)`; isolation level, read-only — `ExecWithOptions`; retry on serialization failure or deadlock (`40001`, `40P01`) — `transaction.Retry(ctx, n, fn)` explicitly and only outside an open transaction. Older — a nested `Exec` opens a second independent transaction (own pool connection, deadlock with the outer, own commit).

Reference example — `../../examples/tariff/`.

```go
// internal/domains/billing/tariff/tx_manager.go — one repository, two UPDATEs
// DefaultTariffTxManager Default tariff change: unset the flag on the old one and set it on the new one — atomically
type DefaultTariffTxManager interface {
	Exec(ctx context.Context, fn func(ctx context.Context, repository Repository) error) error
}
```

```go
// internal/workflows/billing/tariff/tx_manager.go — two entities atomically (tariff + outbox)
// CreateTariffTxManager Tariff creation and the tariff.created event in outbox — in one transaction (two modifying queries)
type CreateTariffTxManager interface {
	Exec(ctx context.Context, fn func(
		ctx context.Context,
		tariffRepository tariffdomain.Repository,
		outboxRepository outboxdomain.Repository,
	) error) error
}
```

```go
// internal/app/bootstrap/billing/tariff/repositories_factory.go
import dbtransaction "github.com/exgamer/gosdk-db-core/pkg/transaction"

DefaultTariffTxManager: dbtransaction.NewManager[tariffdomain.Repository](
	postgresClient,
	func(tx *gorm.DB) tariffdomain.Repository { return tariffpostgres.NewRepository(tx) },
),
CreateTariffTxManager: dbtransaction.NewManager2[tariffdomain.Repository, outboxdomain.Repository](
	postgresClient,
	func(tx *gorm.DB) tariffdomain.Repository { return tariffpostgres.NewRepository(tx) },
	func(tx *gorm.DB) outboxdomain.Repository { return outboxpostgres.NewRepository(tx) },
),
```

```go
// usage — SetDefaultTariffCommand (internal/domains/billing/tariff/set_default_tariff_command.go, shortened)
func (c *SetDefaultTariffCommand) Exec(ctx context.Context, id uint, scope ParkingScope) error {
	var changedIDs []uint

	err := c.txManager.Exec(ctx, func(ctx context.Context, repository Repository) error {
		ids, err := c.moveDefault(ctx, repository, id, scope) // steps get the transaction's repository as an argument
		changedIDs = ids

		return err
	})
	if err != nil {
		return refusalError(err) // ErrTariffInactive, ErrDefaultTariffTaken (unique index), ErrTariffStateChanged (0 rows) — 422
	}

	if err := c.cacheRepository.Invalidate(ctx, changedIDs...); err != nil { // after the commit
		errorreporter.CaptureSoft(ctx, err, map[string]string{"component": "tariff_cache"})
	}

	return nil
}

func (c *SetDefaultTariffCommand) moveDefault(ctx context.Context, repository Repository, id uint, scope ParkingScope) ([]uint, error) {
	tariff, err := repository.GetByID(ctx, id, scope)
	if err != nil {
		return nil, err
	}

	if tariff == nil {
		return nil, exception.NewNotFoundException(errors.New("тариф не найден"), false)
	}

	if err := tariff.CanMakeDefault(); err != nil { // transition validity — on the entity
		return nil, err
	}

	if tariff.IsDefault() { // a repeated request writes nothing and keeps the cache
		return nil, nil
	}

	if err := tariff.MakeDefault(); err != nil {
		return nil, err
	}

	changedIDs, err := c.unsetPrevious(ctx, repository, tariff.ParkingID) // conditional UPDATE; already unset concurrently — not an error
	if err != nil {
		return nil, err
	}

	// this transition's repository method — a conditional UPDATE, no generic state setter (../../../backend/architecture/entity.md, «State transition»)
	if err := repository.MakeDefault(ctx, tariff.ID); err != nil {
		return nil, err
	}

	return append(changedIDs, tariff.ID), nil
}
```

Rules:
- A scenario (workflow, Command, Service) making more than one modifying query without a transaction — `multi-write-without-transaction`; a transaction around one modifying query without a lock — `needless-transaction` (levels — `approaches/process/review-tags.md`).
- Inside `fn` — only repositories from the arguments (on `tx`). A repository from a struct field, a **domain service or Command** inside `fn` writes outside the transaction (the manager rebuilds only repositories) — tag `tx-bypassed-by-service`. A workflow writes via repositories (O-7).
- Reads inside `fn` allowed (`GetByID`/`GetDefaultByParkingID` in `SetDefaultTariffCommand`) — via repositories from the arguments; a read through the pool (a repository from a field, a service) uses another connection and snapshot — does not see the transaction's writes and takes no lock in it (`tx-bypassed-by-service`). The "checked — wrote" race is closed not by the transaction but per `../../../backend/patterns/concurrency.md`: unique index, condition in `UPDATE` or a lock (`FOR UPDATE`/`FOR SHARE`) before commit; do not move pre-write checks into `fn` for this.
- Tests: a manager fake calls `fn` with in-memory repositories — `examples/tariff/internal/testsupport/txfakes`.
- Inside `fn` — no HTTP calls, queue publishing or `time.Sleep` (transaction holds locks). Side effects — via outbox (`../../../backend/patterns/outbox.md`).
- Interface name reflects the operation (`DefaultTariffTxManager`, `CreateTariffTxManager`), not invented mechanics (`EnqueueTxManager` without a queue — tag `service-method-name-mismatch`, `../../conventions.md`, item 20).
- No manual `client.Transaction(func(tx *gorm.DB) error {...})` in a repository: a repository method runs one query (`../../conventions.md`, item 15b); several queries in one transaction — a service, Command or workflow via `txManager.Exec`.

## Pagination

- `SetTimeout(n)`: db-core ≥ v1.4.0 — a real `Duration` (`SetTimeout(5*time.Second)`), a value under a millisecond — seconds (`SetTimeout(10)` — 10 s); older — only seconds as a number: the helper multiplies by `time.Second`, `SetTimeout(10*time.Second)` overflows int64, the list always returns 500 (tag `paginator-timeout-units`, `gocheck` by the project's db-core version); not called — 10 s.
- Sorting from the client (`Paging.OrderBy`, `order_by`): db-core ≥ v1.4.0 — only a column with `asc`/`desc`, otherwise `pagination.ErrInvalidOrderBy` — the service answers 400/422 (`errors.Is`), not 500; sorting by an expression — in the query callback; a page ≤ 1000 rows (`MaxLimitCeiling`, `MaxLimit` is not read from the request), no `order_by` — primary key descending. Older — `OrderBy` goes into `ORDER BY` as is (SQL injection): the column only from the service's whitelist. A LIKE/ILIKE pattern from input — `helpers.EscapeLike` (≥ v1.4.0).
- `per_page` not passed (0) → helper default 30 (organization default — slot `org.api`, «List defaults»): `SetPerPage(0)` overwrites it and the SDK substitutes 20 — call `SetPerPage` only when `PerPage > 0` (or 30 in the request mapper). `page` 0/not passed → 1 in the entrypoint mapper (`../../../backend/architecture/rest-api.md`, «Input validation»); the helper also does it, but is not the only offset calculation.
- Empty scope — explicit `WHERE FALSE`, not `IN ?` with an empty list.

```go
func (r *Repository) Paginated(ctx context.Context, search *tariffdomain.Search) (*pagination.Paginated[tariffdomain.Tariff], error) {
	// the helper scans into the model: entity state is unexported, GORM will not fill it — the mapper builds entities
	helper := helpers.NewGormPaginatedHelper[tariff](ctx, r.client).
		SetTimeout(10) // 10 s on any db-core: before v1.4.0 only a number of seconds

	if search.PerPage > 0 {
		helper = helper.SetPerPage(search.PerPage)
	}

	paginated, err := helper.Paginated(search.Page, func(db *gorm.DB) *gorm.DB {
		query := db.Model(&tariff{}).Where("deleted_at IS NULL")

		// scope — filter field of type ParkingScope: All — no condition, otherwise own only; empty IDs — nothing (../../conventions.md item 7a)
		switch {
		case search.Scope.All: // no condition
		case len(search.Scope.IDs) == 0:
			query = query.Where("FALSE")
		default:
			query = query.Where("parking_id IN ?", search.Scope.IDs)
		}

		if search.ParkingID != 0 {
			query = query.Where("parking_id = ?", search.ParkingID)
		}

		return query.Order("id DESC")
	})
	if err != nil {
		return nil, fmt.Errorf("paginate tariffs failed (parking_id=%d, page=%d): %w", search.ParkingID, search.Page, err)
	}

	return &pagination.Paginated[tariffdomain.Tariff]{
		Items:      modelsToEntities(paginated.Items),
		Pagination: paginated.Pagination,
	}, nil
}
```

**List from several storages** (tariffs from Postgres + their data from another repository or external system): the SDK helper in the main storage's repository computes the page and `*pagination.Pagination`; the repository returns them in a domain DTO `{Items, Pagination}` (like `pagination.Paginated` above), the domain enriches items from other storages without touching `Pagination`, the entrypoint mapper puts it into the response as is. Do not recompute pagination (`total`, `last_page`, `offset`) in the mapper or domain: SDK values are the client contract (slot `org.api`, «Response format»).

```go
// bad: the mapper rebuilds pagination
Pagination: &pagination.Pagination{TotalRecords: total, Page: search.Page, Limit: search.PerPage},

// good: the SDK helper block from the repository — unchanged
Pagination: paginated.Pagination,
```
