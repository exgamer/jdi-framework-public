package tariff

import (
	outboxdomain "example.com/parking-service/internal/domains/billing/outboxtariffevent"
	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
)

func newServicesFactory(repositoriesFactory *repositoriesFactory, outboxMaxAttempts uint) *servicesFactory {
	return &servicesFactory{
		TariffService: tariffdomain.NewService(
			repositoriesFactory.TariffRepository,
			repositoriesFactory.TariffCacheRepository,
		),
		GetDefaultTariffQuery: tariffdomain.NewGetDefaultTariffQuery(
			repositoriesFactory.TariffRepository,
			repositoriesFactory.TariffCacheRepository,
		),
		SetDefaultTariffCommand: tariffdomain.NewSetDefaultTariffCommand(
			repositoriesFactory.TariffCacheRepository,
			repositoriesFactory.DefaultTariffTxManager,
		),
		DeactivateParkingTariffsCommand: tariffdomain.NewDeactivateParkingTariffsCommand(
			repositoriesFactory.TariffRepository,
			repositoriesFactory.TariffCacheRepository,
		),
		PublishOutboxTariffEventCommand: outboxdomain.NewPublishOutboxTariffEventCommand(
			repositoriesFactory.OutboxRepository,
			repositoriesFactory.OutboxEventPublisher,
			repositoriesFactory.FailedAttemptTxManager,
			outboxMaxAttempts,
		),
	}
}

type servicesFactory struct {
	TariffService                   *tariffdomain.Service
	GetDefaultTariffQuery           *tariffdomain.GetDefaultTariffQuery
	SetDefaultTariffCommand         *tariffdomain.SetDefaultTariffCommand
	DeactivateParkingTariffsCommand *tariffdomain.DeactivateParkingTariffsCommand
	PublishOutboxTariffEventCommand *outboxdomain.PublishOutboxTariffEventCommand
}
