package tariff

import (
	"example.com/parking-service/internal/common"
	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
)

func rowToEntity(row *tariffRow) *tariffdomain.Tariff {
	if row == nil {
		return nil
	}

	fields := tariffdomain.Tariff{
		ID:           row.ID,
		PartnerID:    row.PartnerID,
		Name:         row.Name,
		Currency:     common.Currency(row.Currency),
		GraceMinutes: row.GraceMinutes,
		Price:        row.Price,
	}

	return tariffdomain.RestoreTariff(fields, tariffdomain.TariffState{IsDefault: row.IsDefault, IsActive: row.IsActive})
}

func rowsToEntities(rows []*tariffRow) []*tariffdomain.Tariff {
	tariffs := make([]*tariffdomain.Tariff, 0, len(rows))

	for _, row := range rows {
		tariffs = append(tariffs, rowToEntity(row))
	}

	return tariffs
}
