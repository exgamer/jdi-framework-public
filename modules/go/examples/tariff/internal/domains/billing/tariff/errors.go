package tariff

import "example.com/parking-service/pkg/apperror"

var (
	// ErrTariffNotFound Тариф не существует или вне скоупа партнёров
	ErrTariffNotFound = apperror.NotFound("тариф не найден")
	// ErrTariffInactive Переход недопустим для отключённого тарифа
	ErrTariffInactive = apperror.Unprocessable("тариф отключён")
	// ErrTariffStateChanged Условный UPDATE перехода изменил 0 строк: состояние сменилось после чтения
	ErrTariffStateChanged = apperror.Unprocessable("состояние тарифа изменилось, повторите запрос")
	// ErrDefaultTariffTaken У партнёра уже есть тариф по умолчанию: запись нарушила уникальный индекс (параллельная смена)
	ErrDefaultTariffTaken = apperror.Unprocessable("у партнёра уже назначен тариф по умолчанию, повторите запрос")
)

// newValidationError Ошибка по полям; пусто — nil, вызывающий проверяет обычным err != nil
func newValidationError(fields map[string]string) error {
	if len(fields) == 0 {
		return nil
	}

	return apperror.Validation(fields)
}
