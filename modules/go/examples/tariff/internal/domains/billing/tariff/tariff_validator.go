package tariff

import (
	"fmt"
	"strings"
)

// MaxGraceMinutes Доп. время на выезд — не больше суток
const MaxGraceMinutes = 1440

// ValidateTariff Инварианты нового тарифа без данных хранилища; нарушение — apperror.Validation по полям.
// Проверки по данным (партнёр, его валюта, лимит цены) — у вызывающего через репозитории
func ValidateTariff(tariff *Tariff) error {
	fields := map[string]string{}

	if strings.TrimSpace(tariff.Name) == "" {
		fields["name"] = "название обязательно"
	}

	if !tariff.Currency.IsValid() {
		fields["currency"] = "валюта не поддерживается"
	}

	if tariff.Price <= 0 {
		fields["price"] = "цена должна быть больше нуля"
	}

	if tariff.GraceMinutes < 0 || tariff.GraceMinutes > MaxGraceMinutes {
		fields["grace_minutes"] = fmt.Sprintf("доп. время — от 0 до %d минут", MaxGraceMinutes)
	}

	return newValidationError(fields)
}

// ValidatePatch Инварианты частичного обновления: проверяются только переданные поля
func ValidatePatch(patch *Patch) error {
	fields := map[string]string{}

	if patch.Name != nil && strings.TrimSpace(*patch.Name) == "" {
		fields["name"] = "название не может быть пустым"
	}

	if patch.GraceMinutes != nil && (*patch.GraceMinutes < 0 || *patch.GraceMinutes > MaxGraceMinutes) {
		fields["grace_minutes"] = fmt.Sprintf("доп. время — от 0 до %d минут", MaxGraceMinutes)
	}

	return newValidationError(fields)
}
