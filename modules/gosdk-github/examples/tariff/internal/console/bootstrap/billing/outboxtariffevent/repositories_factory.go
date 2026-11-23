package outboxtariffevent

import (
	dbtransaction "github.com/exgamer/gosdk-db-core/pkg/transaction"
	"github.com/exgamer/gosdk-rabbit-core/pkg/rabbitmq"
	"gorm.io/gorm"

	outboxdomain "example.com/parking-service/internal/domains/billing/outboxtariffevent"
	outboxpostgres "example.com/parking-service/internal/infrastructure/postgres/billing/outboxtariffevent"
	outboxrabbit "example.com/parking-service/internal/infrastructure/rabbit/billing/outboxtariffevent"
)

func newRepositoriesFactory(postgresClient *gorm.DB, publisher *rabbitmq.Publisher) *repositoriesFactory {
	return &repositoriesFactory{
		OutboxRepository:     outboxpostgres.NewRepository(postgresClient),
		OutboxEventPublisher: outboxrabbit.NewPublisher(publisher),
		FailedAttemptTxManager: dbtransaction.NewManager[outboxdomain.Repository](
			postgresClient,
			func(tx *gorm.DB) outboxdomain.Repository { return outboxpostgres.NewRepository(tx) },
		),
	}
}

type repositoriesFactory struct {
	OutboxRepository       outboxdomain.Repository
	OutboxEventPublisher   outboxdomain.EventPublisher
	FailedAttemptTxManager outboxdomain.FailedAttemptTxManager
}
