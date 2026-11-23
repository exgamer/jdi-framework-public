package outboxtariffevent

import (
	"example.com/parking-service/internal/common"
	outboxdomain "example.com/parking-service/internal/domains/billing/outboxtariffevent"
)

func modelToEntity(model *outboxTariffEvent) *outboxdomain.OutboxTariffEvent {
	if model == nil {
		return nil
	}

	return outboxdomain.RestoreOutboxTariffEvent(outboxdomain.OutboxTariffEvent{
		ID:           model.ID,
		TariffID:     model.TariffID,
		ParkingID:    model.ParkingID,
		Name:         model.Name,
		Currency:     common.Currency(model.Currency),
		GraceMinutes: model.GraceMinutes,
		Price:        model.Price,
		RoutingKey:   model.RoutingKey,
		Attempts:     model.Attempts,
		PublishedAt:  model.PublishedAt,
	}, outboxdomain.OutboxTariffEventState{Status: outboxdomain.Status(model.Status)})
}

func entityToModel(entity *outboxdomain.OutboxTariffEvent) *outboxTariffEvent {
	if entity == nil {
		return nil
	}

	return &outboxTariffEvent{
		ID:           entity.ID,
		TariffID:     entity.TariffID,
		ParkingID:    entity.ParkingID,
		Name:         entity.Name,
		Currency:     string(entity.Currency),
		GraceMinutes: entity.GraceMinutes,
		Price:        entity.Price,
		RoutingKey:   entity.RoutingKey,
		Status:       uint(entity.Status()),
		Attempts:     entity.Attempts,
		PublishedAt:  entity.PublishedAt,
	}
}
