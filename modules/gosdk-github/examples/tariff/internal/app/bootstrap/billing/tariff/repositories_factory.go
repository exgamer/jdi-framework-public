package tariff

import (
	dbtransaction "github.com/exgamer/gosdk-db-core/pkg/transaction"
	"github.com/exgamer/gosdk-rabbit-core/pkg/rabbitmq"
	"github.com/redis/go-redis/v9"
	"gorm.io/gorm"

	outboxdomain "example.com/parking-service/internal/domains/billing/outboxtariffevent"
	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	parkingdomain "example.com/parking-service/internal/domains/handbook/parking"
	"example.com/parking-service/internal/infrastructure/http/cityparking/pricelimits"
	"example.com/parking-service/internal/infrastructure/http/partnerbilling/tariffs"
	outboxpostgres "example.com/parking-service/internal/infrastructure/postgres/billing/outboxtariffevent"
	tariffpostgres "example.com/parking-service/internal/infrastructure/postgres/billing/tariff"
	parkingpostgres "example.com/parking-service/internal/infrastructure/postgres/handbook/parking"
	outboxrabbit "example.com/parking-service/internal/infrastructure/rabbit/billing/outboxtariffevent"
	tariffredis "example.com/parking-service/internal/infrastructure/redis/billing/tariff"
	tariffworkflow "example.com/parking-service/internal/workflows/billing/tariff"
)

func newRepositoriesFactory(
	postgresClient *gorm.DB,
	redisClient *redis.Client,
	publisher *rabbitmq.Publisher,
	integrationsConfig *integrationsConfig,
) *repositoriesFactory {
	return &repositoriesFactory{
		TariffRepository:      tariffpostgres.NewRepository(postgresClient),
		TariffCacheRepository: tariffredis.NewRepository(redisClient),
		ParkingRepository:     parkingpostgres.NewRepository(postgresClient),
		OutboxRepository:      outboxpostgres.NewRepository(postgresClient),
		OutboxEventPublisher:  outboxrabbit.NewPublisher(publisher),
		PriceLimitRepository: pricelimits.NewRepository(
			integrationsConfig.CityParkingBaseURL,
			integrationsConfig.cityParkingTimeout(),
		),
		TariffNotifier: tariffs.NewNotifier(
			integrationsConfig.PartnerBillingBaseURL,
			integrationsConfig.partnerBillingTimeout(),
		),
		DefaultTariffTxManager: dbtransaction.NewManager[tariffdomain.Repository](
			postgresClient,
			func(tx *gorm.DB) tariffdomain.Repository { return tariffpostgres.NewRepository(tx) },
		),
		FailedAttemptTxManager: dbtransaction.NewManager[outboxdomain.Repository](
			postgresClient,
			func(tx *gorm.DB) outboxdomain.Repository { return outboxpostgres.NewRepository(tx) },
		),
		CreateTariffTxManager: dbtransaction.NewManager2[tariffdomain.Repository, outboxdomain.Repository](
			postgresClient,
			func(tx *gorm.DB) tariffdomain.Repository { return tariffpostgres.NewRepository(tx) },
			func(tx *gorm.DB) outboxdomain.Repository { return outboxpostgres.NewRepository(tx) },
		),
	}
}

type repositoriesFactory struct {
	TariffRepository       tariffdomain.Repository
	TariffCacheRepository  tariffdomain.CacheRepository
	ParkingRepository      parkingdomain.Repository
	OutboxRepository       outboxdomain.Repository
	OutboxEventPublisher   outboxdomain.EventPublisher
	PriceLimitRepository   tariffdomain.PriceLimitRepository
	TariffNotifier         tariffworkflow.TariffNotifier
	DefaultTariffTxManager tariffdomain.DefaultTariffTxManager
	FailedAttemptTxManager outboxdomain.FailedAttemptTxManager
	CreateTariffTxManager  tariffworkflow.CreateTariffTxManager
}
