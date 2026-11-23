package tariff

import (
	"context"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	tariffworkflow "example.com/parking-service/internal/workflows/billing/tariff"
)

// tariffService Чтение и правка тарифов в скоупе
type tariffService interface {
	GetByID(ctx context.Context, id int64, scope tariffdomain.PartnerScope) (*tariffdomain.Tariff, error)
	Paginated(ctx context.Context, search *tariffdomain.Search) (*tariffdomain.Paginated, error)
	Update(ctx context.Context, id int64, scope tariffdomain.PartnerScope, patch *tariffdomain.Patch) (*tariffdomain.Tariff, error)
}

// tariffTransition Переход состояния тарифа в скоупе
type tariffTransition interface {
	Exec(ctx context.Context, id int64, scope tariffdomain.PartnerScope) (*tariffdomain.Tariff, error)
}

type createTariffWorkflow interface {
	Exec(ctx context.Context, params *tariffworkflow.CreateTariffParams) (*tariffdomain.Tariff, error)
}
