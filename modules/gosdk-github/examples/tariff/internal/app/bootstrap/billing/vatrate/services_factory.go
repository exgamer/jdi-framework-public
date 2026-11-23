package vatrate

import (
	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
)

func newServicesFactory(repositoriesFactory *repositoriesFactory) *servicesFactory {
	return &servicesFactory{
		VatRateService: vatratedomain.NewService(repositoriesFactory.VatRateRepository),
	}
}

type servicesFactory struct {
	VatRateService *vatratedomain.Service
}
