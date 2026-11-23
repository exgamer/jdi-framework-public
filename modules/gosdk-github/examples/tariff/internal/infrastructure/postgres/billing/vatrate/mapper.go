package vatrate

import (
	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
)

func modelToEntity(model *vatRate) *vatratedomain.VatRate {
	if model == nil {
		return nil
	}

	return &vatratedomain.VatRate{
		ID:        model.ID,
		Name:      model.Name,
		Percent:   model.Percent,
		CreatedAt: model.CreatedAt,
	}
}

func entityToModel(entity *vatratedomain.VatRate) *vatRate {
	if entity == nil {
		return nil
	}

	return &vatRate{
		ID:        entity.ID,
		Name:      entity.Name,
		Percent:   entity.Percent,
		CreatedAt: entity.CreatedAt,
	}
}
