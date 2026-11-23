package tariff

import (
	"context"
	"fmt"

	rediscore "github.com/exgamer/gosdk-redis-core/pkg/redis"
	"github.com/redis/go-redis/v9"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
)

func NewRepository(client *redis.Client) *Repository {
	return &Repository{
		client: client,
	}
}

// Repository Кеш тарифов в Redis по ID с TTL; сброс нескольких — одним UNLINK
//
// Author: First Last <name@example.com>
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

// Invalidate Все ключи одним UNLINK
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
