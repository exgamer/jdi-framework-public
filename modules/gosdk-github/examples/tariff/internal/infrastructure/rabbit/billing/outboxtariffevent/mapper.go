package outboxtariffevent

import (
	outboxdomain "example.com/parking-service/internal/domains/billing/outboxtariffevent"
)

func entityToMessage(entity *outboxdomain.OutboxTariffEvent) *eventMessage {
	if entity == nil {
		return nil
	}

	return &eventMessage{
		EventID:      entity.ID,
		TariffID:     entity.TariffID,
		ParkingID:    entity.ParkingID,
		Name:         entity.Name,
		Currency:     string(entity.Currency),
		GraceMinutes: entity.GraceMinutes,
		Price:        entity.Price,
	}
}
