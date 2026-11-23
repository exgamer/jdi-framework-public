package tariff

import "example.com/parking-service/internal/common"

// CreateTariffParams Данные для создания тарифа
type CreateTariffParams struct {
	PartnerID    int64
	Name         string
	Currency     common.Currency
	GraceMinutes int
	Price        int64
}
