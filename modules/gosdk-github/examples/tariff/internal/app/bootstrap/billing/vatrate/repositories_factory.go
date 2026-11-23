package vatrate

import (
	"gorm.io/gorm"

	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
	vatratepostgres "example.com/parking-service/internal/infrastructure/postgres/billing/vatrate"
)

func newRepositoriesFactory(postgresClient *gorm.DB) *repositoriesFactory {
	return &repositoriesFactory{
		VatRateRepository: vatratepostgres.NewRepository(postgresClient),
	}
}

type repositoriesFactory struct {
	VatRateRepository vatratedomain.Repository
}
