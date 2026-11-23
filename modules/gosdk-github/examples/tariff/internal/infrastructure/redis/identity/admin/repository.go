package admin

import (
	"context"
	"fmt"
	"time"

	rediscore "github.com/exgamer/gosdk-redis-core/pkg/redis"
	"github.com/redis/go-redis/v9"

	admindomain "example.com/parking-service/internal/domains/identity/admin"
)

func NewRepository(client *redis.Client) *Repository {
	return &Repository{
		client: client,
	}
}

// Repository Кеш администратора с правами; TTL задаёт сервис из конфига
//
// Author: First Last <name@example.com>
type Repository struct {
	client *redis.Client
}

func (r *Repository) Get(ctx context.Context, adminID uint) (*admindomain.Admin, error) {
	ctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	model, err := rediscore.NewHelper[admin](ctx, r.client).GetStruct(key(adminID))
	if err != nil {
		return nil, fmt.Errorf("get admin cache failed (admin_id=%d): %w", adminID, err)
	}

	return modelToEntity(model), nil
}

func (r *Repository) Set(ctx context.Context, entity *admindomain.Admin, ttl time.Duration) error {
	ctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	if err := rediscore.NewHelper[admin](ctx, r.client).SetStruct(key(entity.ID), *entityToModel(entity), ttl); err != nil {
		return fmt.Errorf("set admin cache failed (admin_id=%d): %w", entity.ID, err)
	}

	return nil
}
