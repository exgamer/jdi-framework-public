# internal/app/app.go — application initialization

Location: `internal/app/app.go`

Contains:
1. Type `App` embedding `*app.App`
2. `RegisterAndInitKernels(...)` — infrastructure kernels; core ≥ v1.3.0 inits and starts them one by one in this order — a kernel whose `Start` blocks until the end (`ConsoleKernel`) — last, else the kernels after it start only when it ends
3. `RegisterAndInitModules(...)` — business modules
4. Startup checks of mandatory kernel env flags (fail-fast, `../../backend/architecture/service.md`, «Config») — between kernels and modules; no flag — the service does not start. Like the reference example's `requireRedisContextTimeout` (`../examples/tariff/internal/app/app.go`: `REDIS_CONTEXT_TIMEOUT_ENABLED` off — error; redis-core ≥ v1.3.0 — on when unset).

No business logic, no configuration — only assembly and startup checks; configuration — in modules' `config.go`.

## Available Kernels

| Kernel           | Import                        | Purpose                                                 |
|------------------|-------------------------------|---------------------------------------------------------|
| `PostgresKernel` | `gosdk-postgres-core/pkg/app` | PostgreSQL connection, GORM client registered in DI     |
| `HttpKernel`     | `gosdk-http-core/pkg/app`     | Gin router, registered in DI                            |
| `RedisKernel`    | `gosdk-redis-core/pkg/app`    | Redis client, registered in DI                          |
| `RabbitKernel`   | `gosdk-rabbit-core/pkg/app`   | AMQP connection, consumers/publishers registry in DI    |
| `SentryKernel`   | `gosdk-sentry-core/pkg/app`   | Sends `errorreporter` errors to Sentry (`SENTRY_DSN`); separate module — without it events silently go nowhere (`capabilities.md`) |

## Console application

`cmd/console` — a separate binary with its own kernels (`PostgresKernel`, `RabbitKernel` with `EnablePublisher()` when publishing to the broker, `ConsoleKernel` — last) and console modules (`&outboxtariffevent.Module{Console: consoleKernel}`); `HttpKernel` and the service's consumers are not included. Command path, console module, `commands_factory.go`, migrations — `../structure.md`, «Entrypoint Layer»; reference example — `examples/tariff` (README, `internal/console/bootstrap/billing/outboxtariffevent/`).

## Module order matters

Module B takes module A's service via DI — A is registered first (`&auth.Module{}` before `&tariff.Module{}` in `examples/tariff/internal/app/app.go`). Allowed and forbidden dependency forms — `../structure.md`, «Bootstrap module dependencies».

## Template

Reference example — `../examples/tariff/internal/app/app.go`.

```go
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
	"example.com/parking-service/internal/app/bootstrap/identity/auth"
	"example.com/parking-service/internal/app/bootstrap/system/healthcheck"
)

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

	// owner modules before consumers: auth registers the admin service tariff resolves
	err = appInstance.RegisterAndInitModules(
		&healthcheck.Module{},
		&auth.Module{},
		&tariff.Module{},
	)
	if err != nil {
		return nil, err
	}

	return appInstance, nil
}

// registerCors CORS on the whole router before routes are registered (`../structure.md`, «Module routes»)
func registerCors(a *app.App) error {
	router, err := httpDI.GetRouter(a.Container)
	if err != nil {
		return err
	}

	router.Use(middleware.CorsMiddleware(a))

	return nil
}

func requireRedisContextTimeout(client *redis.Client) error {
	if !client.Options().ContextTimeoutEnabled {
		return errors.New("REDIS_CONTEXT_TIMEOUT_ENABLED must be true: redis calls ignore context deadlines otherwise")
	}

	return nil
}
```
