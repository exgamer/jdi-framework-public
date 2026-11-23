package vatrate

import (
	"fmt"
	"strings"
)

// ValidateVatRate Инварианты новой ставки НДС; ошибки по полям, пусто — ставка корректна
func ValidateVatRate(vatRate *VatRate) map[string]any {
	fieldErrors := map[string]any{}

	if strings.TrimSpace(vatRate.Name) == "" {
		fieldErrors["name"] = "название обязательно"
	}

	if vatRate.Percent > MaxPercent {
		fieldErrors["percent"] = fmt.Sprintf("ставка не больше %d %%", MaxPercent)
	}

	return fieldErrors
}
