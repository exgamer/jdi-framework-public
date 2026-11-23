# Redis

Package: `github.com/exgamer/gosdk-redis-core/pkg/redis` (as in the reference example's `go.mod`)

## Key scheme

Rule — `../../../backend/patterns/cache.md` (service prefix, all value parameters in the key). In Go the prefix is a constant in the repository file:

```
{service-name}:{entity}:{id}
{service-name}:{entity}:{field1}:{field2}   // composite key if needed

# Examples:
{service}:tariff:123
{service}:tariff-periods:123
{service}:session:42:A123BC    // parkingId:licensePlate
```

## Helper methods

Helper type — the cache model from `model.go`, not the domain entity: unexported entity state (`isActive`, `isDefault`) does not reach JSON (`../../structure.md`, «Infrastructure Layer»).

```go
helper := rediscore.NewHelper[product](ctx, r.client)

helper.SetStruct("key", model, 2*time.Hour)
model, err := helper.GetStruct("key")   // nil, nil if not found

helper.SetArray("key", models, 1*time.Hour)
models, err := helper.GetArray("key")

helper.SetString("key", "value", 30*time.Minute)
value, err := helper.GetString("key")
```

redis-core ≥ v1.3.0: the same methods with the call context first — `GetStructContext(ctx, …)`, `SetStructContext`, … (a per-call timeout without a new helper), `Delete`/`Exists`, a lock with an owner token — `TryLock(key, ttl)` / `Unlock(key, token)` (`unsafe-distributed-lock` — not by hand); `SetArray` with an empty slice writes `[]` (an empty result is cached).

## Repository example

Module — `model.go` (cache model), `mapper.go` (model ↔ entity, built via `Restore*`; names — as in `postgres.md`, «Mapper»), `repository.go`. Each call — own short timeout (`context.WithTimeout`, `../../checklist.md` item 19; cache must not hold a request longer than the DB), error wrapped with the ID (item 20), key — only via the prefix constant. Reference example — `../../examples/tariff/internal/infrastructure/redis/billing/tariff/`.

```go
// model.go
type tariff struct {
	ID        uint
	ParkingID uint
	Name      string
	IsDefault bool
	IsActive  bool
}

// mapper.go
func modelToEntity(model *tariff) *tariffdomain.Tariff {
	if model == nil {
		return nil
	}

	return tariffdomain.RestoreTariff(tariffdomain.Tariff{
		ID:        model.ID,
		ParkingID: model.ParkingID,
		Name:      model.Name,
	}, tariffdomain.TariffState{IsDefault: model.IsDefault, IsActive: model.IsActive})
}

func entityToModel(entity *tariffdomain.Tariff) *tariff {
	if entity == nil {
		return nil
	}

	return &tariff{
		ID:        entity.ID,
		ParkingID: entity.ParkingID,
		Name:      entity.Name,
		IsDefault: entity.IsDefault(),
		IsActive:  entity.IsActive(),
	}
}

// repository.go
const (
	keyPrefix = "{service}:tariff:"
	ttl       = 2 * time.Hour
	timeout   = 2 * time.Second
)

func NewRepository(client *redis.Client) *Repository {
	return &Repository{
		client: client,
	}
}

type Repository struct {
	client *redis.Client
}

func (r *Repository) GetByID(ctx context.Context, id uint) (*tariffdomain.Tariff, error) {
	ctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	model, err := rediscore.NewHelper[tariff](ctx, r.client).GetStruct(key(id))
	if err != nil {
		return nil, fmt.Errorf("get tariff cache failed (tariff_id=%d): %w", id, err)
	}

	return modelToEntity(model), nil
}

func (r *Repository) Set(ctx context.Context, entity *tariffdomain.Tariff) error {
	ctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	if err := rediscore.NewHelper[tariff](ctx, r.client).SetStruct(key(entity.ID), *entityToModel(entity), ttl); err != nil {
		return fmt.Errorf("set tariff cache failed (tariff_id=%d): %w", entity.ID, err)
	}

	return nil
}

// Invalidate All keys in one UNLINK
func (r *Repository) Invalidate(ctx context.Context, ids ...uint) error {
	if len(ids) == 0 {
		return nil
	}

	keys := make([]string, 0, len(ids))

	for _, id := range ids {
		keys = append(keys, key(id))
	}

	ctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	if err := r.client.Unlink(ctx, keys...).Err(); err != nil {
		return fmt.Errorf("invalidate tariff cache failed (tariff_ids=%v): %w", ids, err)
	}

	return nil
}

// key Cache key of a tariff by ID (own file key.go: methods share it, the receiver is not used)
func key(id uint) string {
	return keyPrefix + strconv.FormatUint(uint64(id), 10)
}
```

Redis repository timeouts work only with `REDIS_CONTEXT_TIMEOUT_ENABLED` on (`gosdk-redis-core` ≥ v1.0.3): without `ContextTimeoutEnabled` go-redis ignores the context deadline on socket reads (waits `ReadTimeout` × retries), `context.WithTimeout` has no effect. redis-core ≥ v1.3.0 — on when the variable is unset (`RedisKernel`; a hand-built `RedisConfig{}` — off), older — only with `=true`. The flag is checked at startup: off (`=false`, or unset before v1.3.0) — the service does not start (reference example — `requireRedisContextTimeout` in `examples/tariff/internal/app/app.go`; tag `redis-context-timeout-disabled`).
