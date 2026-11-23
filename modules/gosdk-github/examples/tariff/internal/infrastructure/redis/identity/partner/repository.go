package partner

import (
	"context"
	"fmt"
	"time"

	"github.com/redis/go-redis/v9"
)

func NewRepository(client *redis.Client) *Repository {
	return &Repository{
		client: client,
	}
}

// Repository Использованные nonce подписей партнёра; SET NX — атомарно, два одинаковых запроса не пройдут оба
//
// Author: First Last <name@example.com>
type Repository struct {
	client *redis.Client
}

func (r *Repository) Remember(ctx context.Context, nonce string, ttl time.Duration) (bool, error) {
	ctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	fresh, err := r.client.SetNX(ctx, nonceKeyPrefix+nonce, 1, ttl).Result()
	if err != nil {
		return false, fmt.Errorf("remember signature nonce failed: %w", err)
	}

	return fresh, nil
}
