package outboxtariffevent

import (
	consoleapp "github.com/exgamer/gosdk-console-core/pkg/app"
	"github.com/exgamer/gosdk-core/pkg/app"
	postgresDI "github.com/exgamer/gosdk-postgres-core/pkg/di"
	rabbitDI "github.com/exgamer/gosdk-rabbit-core/pkg/di"

	outboxconfig "example.com/parking-service/internal/app/bootstrap/billing/outboxtariffevent"
	outboxrabbit "example.com/parking-service/internal/infrastructure/rabbit/billing/outboxtariffevent"
)

// Module Консольная сборка outbox-событий тарифов: команда повтора и сервисы для неё; нужны PostgresKernel и RabbitKernel с EnablePublisher
type Module struct {
	// Console Ядро, в которое добавляется команда; до его Start
	Console *consoleapp.ConsoleKernel
}

func (m *Module) Name() string {
	return "outboxtariffevent"
}

func (m *Module) Init(a *app.App) error {
	postgresClient, err := postgresDI.GetDefaultPostgresConnection(a.Container)
	if err != nil {
		return err
	}

	publishersRegistry, err := rabbitDI.GetRabbitPublishersRegistry(a.Container)
	if err != nil {
		return err
	}

	if err := publishersRegistry.Register(outboxrabbit.NewPublisherDefinition()); err != nil {
		return err
	}

	publisher, err := publishersRegistry.Get(outboxrabbit.PublisherName)
	if err != nil {
		return err
	}

	maxAttempts, err := outboxconfig.LoadMaxAttempts()
	if err != nil {
		return err
	}

	retryConfig, err := loadRetryConfig()
	if err != nil {
		return err
	}

	repositoriesFactory := newRepositoriesFactory(postgresClient, publisher)
	servicesFactory := newServicesFactory(repositoriesFactory, retryConfig, maxAttempts)
	commandsFactory := newCommandsFactory(servicesFactory)

	m.Console.AddCommand(commandsFactory.RetryCommand)

	return nil
}
