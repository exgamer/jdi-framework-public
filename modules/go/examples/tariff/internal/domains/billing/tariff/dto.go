package tariff

import "slices"

// PartnerScope Скоуп партнёров из точки входа: нулевое значение — ни одного, «без ограничения» — только All: true
type PartnerScope struct {
	All bool
	IDs []int64
}

// Allows Партнёр в скоупе: при All — любой, иначе — из IDs; пустой IDs — ни один
func (s PartnerScope) Allows(partnerID int64) bool {
	return s.All || slices.Contains(s.IDs, partnerID)
}

// IsEmpty Скоуп не пропускает ни одного партнёра — запрос к хранилищу не нужен
func (s PartnerScope) IsEmpty() bool {
	return !s.All && len(s.IDs) == 0
}

// Search Фильтр списка тарифов
type Search struct {
	// PartnerID 0 — все партнёры скоупа
	PartnerID int64
	Scope     PartnerScope
	// Page Номер страницы с 1
	Page    int
	PerPage int
}

// Paginated Страница списка тарифов
type Paginated struct {
	Items []*Tariff
	// Total Всего тарифов по фильтру, не только на странице
	Total int64
}

// Patch Частичное обновление тарифа: nil — поле не меняется
type Patch struct {
	Name         *string
	GraceMinutes *int
}

// TariffState Сохранённое состояние тарифа для RestoreTariff: поля по имени — флаги не перепутать местами
type TariffState struct {
	IsDefault bool
	IsActive  bool
}
