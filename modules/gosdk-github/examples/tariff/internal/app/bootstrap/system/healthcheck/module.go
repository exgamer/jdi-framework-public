package healthcheck

import (
	"context"
	"errors"

	amqpdriver "github.com/ThreeDotsLabs/watermill-amqp/v2/pkg/amqp"
	"github.com/exgamer/gosdk-core/pkg/app"
	"github.com/exgamer/gosdk-core/pkg/di"
	httpDI "github.com/exgamer/gosdk-http-core/pkg/di"
	postgresDI "github.com/exgamer/gosdk-postgres-core/pkg/di"
	rabbitDI "github.com/exgamer/gosdk-rabbit-core/pkg/di"
	redisDI "github.com/exgamer/gosdk-redis-core/pkg/di"
	"github.com/redis/go-redis/v9"
	"gorm.io/gorm"

	healthcheckhttp "example.com/parking-service/internal/entrypoints/system/http/healthcheck"
)

// Module Пробы liveness/readiness; нужны PostgresKernel, RedisKernel, RabbitKernel и HttpKernel
type Module struct {
}

func (m *Module) Name() string {
	return "healthcheck"
}

func (m *Module) Init(a *app.App) error {
	postgresClient, err := postgresDI.GetDefaultPostgresConnection(a.Container)
	if err != nil {
		return err
	}

	redisClient, err := redisDI.GetRedisClient(a.Container)
	if err != nil {
		return err
	}

	rabbitConnection, err := rabbitDI.GetRabbitConnection(a.Container)
	if err != nil {
		return err
	}

	router, err := httpDI.GetRouter(a.Container)
	if err != nil {
		return err
	}

	baseConfig, err := di.GetBaseConfig(a.Container)
	if err != nil {
		return err
	}

	handler := healthcheckhttp.NewHandler(
		baseConfig.Version,
		healthcheckhttp.Dependency{Name: "postgres", Probe: postgresProbe(postgresClient)},
		healthcheckhttp.Dependency{Name: "redis", Probe: redisProbe(redisClient)},
		healthcheckhttp.Dependency{Name: "rabbitmq", Probe: rabbitProbe(rabbitConnection)},
	)

	healthcheckhttp.SetRoutes(a, router, handler)

	return nil
}

func postgresProbe(db *gorm.DB) func(ctx context.Context) error {
	return func(ctx context.Context) error {
		sqlDB, err := db.DB()
		if err != nil {
			return err
		}

		return sqlDB.PingContext(ctx)
	}
}

func redisProbe(client *redis.Client) func(ctx context.Context) error {
	return func(ctx context.Context) error {
		return client.Ping(ctx).Err()
	}
}

// rabbitProbe Соединение переподключается само; пока оно не восстановлено, публикация и consumer-ы стоят
func rabbitProbe(connection *amqpdriver.ConnectionWrapper) func(ctx context.Context) error {
	return func(_ context.Context) error {
		if !connection.IsConnected() {
			return errors.New("rabbitmq connection is not established")
		}

		return nil
	}
}
