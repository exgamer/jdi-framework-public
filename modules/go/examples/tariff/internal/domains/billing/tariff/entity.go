package tariff

import "example.com/parking-service/internal/common"

// Tariff Тариф партнёра: цена часа и доп. время на выезд в валюте партнёра; состояние (по умолчанию, активен) меняют только переходы
//
// Author: First Last <name@example.com>
type Tariff struct {
	ID        int64
	PartnerID int64
	Name      string
	// Currency Валюта тарифа — валюта расчётов партнёра
	Currency common.Currency
	// GraceMinutes Доп. время на выезд после оплаты (минуты). 0 = отключено
	GraceMinutes int
	// Price Цена часа стоянки в минимальных единицах валюты (тиын для KZT)
	Price int64
	// isDefault Тариф по умолчанию у партнёра, у партнёра он один
	isDefault bool
	// isActive Тариф применяется к новым стоянкам; отключённый в работу не возвращается
	isActive bool
}

// NewTariff Новый тариф из полей без состояния: активный, не по умолчанию — флаг ставится отдельным переходом
func NewTariff(fields Tariff) *Tariff {
	fields.isDefault = false
	fields.isActive = true

	return &fields
}

// RestoreTariff Сборка тарифа из хранилища с сохранённым состоянием; только для мапперов инфраструктуры и тестов
func RestoreTariff(fields Tariff, state TariffState) *Tariff {
	fields.isDefault = state.IsDefault
	fields.isActive = state.IsActive

	return &fields
}

func (t *Tariff) IsDefault() bool {
	return t.isDefault
}

func (t *Tariff) IsActive() bool {
	return t.isActive
}

// CanMakeDefault Тарифом по умолчанию становится только активный; ошибка — причина отказа (422)
func (t *Tariff) CanMakeDefault() error {
	if !t.isActive {
		return ErrTariffInactive
	}

	return nil
}

// MakeDefault Переход «тариф по умолчанию»; недопустимый — ошибка CanMakeDefault, состояние не меняется.
// Метод нужен: команда возвращает изменённый тариф в ответ
func (t *Tariff) MakeDefault() error {
	if err := t.CanMakeDefault(); err != nil {
		return err
	}

	t.isDefault = true

	return nil
}

// CanDeactivate Отключить можно только активный тариф; ошибка — причина отказа (422)
func (t *Tariff) CanDeactivate() error {
	if !t.isActive {
		return ErrTariffInactive
	}

	return nil
}

// Deactivate Переход «отключён»; недопустимый — ошибка CanDeactivate. Отключённый перестаёт быть тарифом по умолчанию;
// метод нужен: команда возвращает изменённый тариф в ответ
func (t *Tariff) Deactivate() error {
	if err := t.CanDeactivate(); err != nil {
		return err
	}

	t.isActive = false
	t.isDefault = false

	return nil
}

// PriceLimit Лимит цены партнёра из внешнего реестра
type PriceLimit struct {
	PartnerID int64
	// MaxPrice Верхняя граница цены часа в минимальных единицах валюты тарифа
	MaxPrice int64
}
