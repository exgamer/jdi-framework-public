package app

import (
	"errors"

	"github.com/exgamer/gosdk-core/pkg/app"
	httpapp "github.com/exgamer/gosdk-http-core/pkg/app"
	httpDI "github.com/exgamer/gosdk-http-core/pkg/di"
	"github.com/exgamer/gosdk-http-core/pkg/middleware"
	postgresapp "github.com/exgamer/gosdk-postgres-core/pkg/app"
	rabbitapp "github.com/exgamer/gosdk-rabbit-core/pkg/app"
	redisapp "github.com/exgamer/gosdk-redis-core/pkg/app"
	redisDI "github.com/exgamer/gosdk-redis-core/pkg/di"
	sentryapp "github.com/exgamer/gosdk-sentry-core/pkg/app"
	"github.com/redis/go-redis/v9"

	"example.com/parking-service/internal/app/bootstrap/billing/tariff"
	"example.com/parking-service/internal/app/bootstrap/billing/vatrate"
	"example.com/parking-service/internal/app/bootstrap/identity/auth"
	"example.com/parking-service/internal/app/bootstrap/system/healthcheck"
)

// App HTTP-сервис
type App struct {
	*app.App
}

func NewApp() (*App, error) {
	appInstance := &App{
		App: app.NewApp(),
	}

	err := appInstance.RegisterAndInitKernels(
		&sentryapp.SentryKernel{},
		&postgresapp.PostgresKernel{},
		&httpapp.HttpKernel{},
		&redisapp.RedisKernel{},
		rabbitapp.NewRabbitKernel().EnableConsumer().EnablePublisher(),
	)
	if err != nil {
		return nil, err
	}

	if err := registerCors(appInstance.App); err != nil {
		return nil, err
	}

	redisClient, err := redisDI.GetRedisClient(appInstance.Container)
	if err != nil {
		return nil, err
	}

	if err := requireRedisContextTimeout(redisClient); err != nil {
		return nil, err
	}

	err = appInstance.RegisterAndInitModules(
		&healthcheck.Module{},
		&auth.Module{},
		&tariff.Module{},
		&vatrate.Module{},
	)
	if err != nil {
		return nil, err
	}

	return appInstance, nil
}

// registerCors CORS на весь роутер до регистрации маршрутов; разрешённые источники — CORS_ALLOWED_ORIGINS
func registerCors(a *app.App) error {
	router, err := httpDI.GetRouter(a.Container)
	if err != nil {
		return err
	}

	router.Use(middleware.CorsMiddleware(a))

	return nil
}

// requireRedisContextTimeout REDIS_CONTEXT_TIMEOUT_ENABLED выключен (redis-core ≥ v1.3.0 включён по умолчанию) — таймауты Redis-репозиториев не действуют, сервис не стартует
func requireRedisContextTimeout(client *redis.Client) error {
	if !client.Options().ContextTimeoutEnabled {
		return errors.New("REDIS_CONTEXT_TIMEOUT_ENABLED must be true: redis calls ignore context deadlines otherwise")
	}

	return nil
}
