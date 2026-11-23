package tariff

import tariffdomain "example.com/parking-service/internal/domains/billing/tariff"

// transitionResult Условный UPDATE перехода не нашёл строку в исходном состоянии — ErrTariffStateChanged
func transitionResult(affected int64) error {
	if affected == 0 {
		return tariffdomain.ErrTariffStateChanged
	}

	return nil
}
