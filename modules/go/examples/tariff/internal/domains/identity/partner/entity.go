package partner

import "example.com/parking-service/internal/common"

// Partner Партнёр — владелец тарифов; только для чтения
//
// Author: First Last <name@example.com>
type Partner struct {
	ID int64
	// IsActive Партнёр работает; отключённому новые тарифы не заводятся
	IsActive bool
	// Currency Валюта расчётов партнёра; тарифы заводятся только в ней
	Currency common.Currency
}
