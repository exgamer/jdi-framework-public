package app

import (
	"testing"

	"github.com/redis/go-redis/v9"
)

// TestRequireRedisContextTimeout_StartFailsWithoutFlag Без REDIS_CONTEXT_TIMEOUT_ENABLED сервис не стартует: таймауты Redis-репозиториев не работали бы
func TestRequireRedisContextTimeout_StartFailsWithoutFlag(t *testing.T) {
	cases := map[string]struct {
		enabled bool
		wantErr bool
	}{
		"enabled":  {true, false},
		"disabled": {false, true},
	}

	for name, tc := range cases {
		client := redis.NewClient(&redis.Options{Addr: "localhost:0", ContextTimeoutEnabled: tc.enabled})

		err := requireRedisContextTimeout(client)
		if closeErr := client.Close(); closeErr != nil {
			t.Fatalf("%s: close: %v", name, closeErr)
		}

		if (err != nil) != tc.wantErr {
			t.Fatalf("%s: got %v, wantErr %v", name, err, tc.wantErr)
		}
	}
}
