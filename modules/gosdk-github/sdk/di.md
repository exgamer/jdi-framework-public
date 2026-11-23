# DI — dependency injection

Package: `github.com/exgamer/gosdk-core/pkg/di` (paths as in the reference example's `go.mod`)

The container is `a.Container` (field of `*app.App`). Register and resolve:

```go
di.Register(a.Container, myService)
svc, err := di.Resolve[*MyService](a.Container)
```

## Rules

- Container — only in assembly: `internal/app/kernel/`, the app's `app.go` (`internal/app/app.go`, console — `internal/console/app.go`) and bootstrap modules' `module.go` (`../structure.md`, «Bootstrap / Application Layer»)
- Import aliases — one set: kernel DI packages `{kernel}DI` (`postgresDI`, `redisDI`, `httpDI`, `rabbitDI`), `github.com/rabbitmq/amqp091-go` — `amqp`, watermill `watermill-amqp/v2/pkg/amqp` — `amqpdriver`, SDK `config` packages — without an alias
- Do not pass `a.Container` to factories, entrypoints (`routes.go`, handlers, middleware), business logic or repositories — they get dependencies as arguments
- Kernel dependencies (connections, router, config) — via kernel helpers (`postgresDI.GetDefaultPostgresConnection`, `redisDI.GetRedisClient`, `httpDI.GetRouter`, `rabbitDI.GetRabbitConnection`), not `di.Resolve`; own types — `di.Resolve[T]` in bootstrap/module (as in `examples/tariff`, `bootstrap/billing/tariff/module.go`)

## Available from DI — core kernel
Package: `github.com/exgamer/gosdk-core/pkg/di`
```go
location, err   := di.GetLocation(a.Container)    // *time.Location
baseConfig, err := di.GetBaseConfig(a.Container)  // *config.BaseConfig
```

## Available from DI — postgres kernel
Package: `github.com/exgamer/gosdk-postgres-core/pkg/di`
```go
// main connection
conn, err := postgresDI.GetDefaultPostgresConnection(a.Container) // *gorm.DB

// add an extra connection
err := postgresDI.AddPostgresConnection(a.Container, "name", &config.PostgresDbConfig{})

// get an extra connection
conn, err := postgresDI.GetPostgresConnection(a.Container, "name") // *gorm.DB
```

## Available from DI — http kernel
Package: `github.com/exgamer/gosdk-http-core/pkg/di`
```go
router, err     := httpDI.GetRouter(a.Container)           // *gin.Engine
httpConfig, err := httpDI.GetHttpConfig(a.Container)       // *config.HttpConfig
metColl, err    := httpDI.GetMetricsCollector(a.Container) // *metrics.Collector
```

## Available from DI — redis kernel
Package: `github.com/exgamer/gosdk-redis-core/pkg/di`
```go
redisClient, err := redisDI.GetRedisClient(a.Container) // *redis.Client
```

## Available from DI — rabbit kernel
Package: `github.com/exgamer/gosdk-rabbit-core/pkg/di`
```go
rabbitClient, err  := rabbitDI.GetRabbitClient(a.Container)             // *rabbitmq.Consumer
consumersReg, err  := rabbitDI.GetRabbitConsumersRegistry(a.Container)  // *app.ConsumersRegistry
publishersReg, err := rabbitDI.GetRabbitPublishersRegistry(a.Container) // *app.PublisherRegistry
conn, err          := rabbitDI.GetRabbitConnection(a.Container)         // *amqp.ConnectionWrapper — kernel connection for DeclareTopology (entrypoint/rabbit.md)
```
