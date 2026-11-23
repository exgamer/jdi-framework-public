package tariff

import (
	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
)

func modelToEntity(model *tariff) *tariffdomain.Tariff {
	if model == nil {
		return nil
	}

	return tariffdomain.RestoreTariff(tariffdomain.Tariff{
		ID:           model.ID,
		ParkingID:    model.ParkingID,
		Name:         model.Name,
		Currency:     model.Currency,
		GraceMinutes: model.GraceMinutes,
		Price:        model.Price,
	}, tariffdomain.TariffState{IsDefault: model.IsDefault, IsActive: model.IsActive})
}

func entityToModel(entity *tariffdomain.Tariff) *tariff {
	if entity == nil {
		return nil
	}

	return &tariff{
		ID:           entity.ID,
		ParkingID:    entity.ParkingID,
		Name:         entity.Name,
		Currency:     entity.Currency,
		IsDefault:    entity.IsDefault(),
		IsActive:     entity.IsActive(),
		GraceMinutes: entity.GraceMinutes,
		Price:        entity.Price,
	}
}
