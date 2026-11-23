package tariff

import "context"

// Repository Тарифы в хранилище; не найден — nil, nil
//
// Author: First Last <name@example.com>
type Repository interface {
	// GetByID Тариф в границах скоупа партнёров; чужой — nil, nil, как несуществующий
	GetByID(ctx context.Context, id int64, scope PartnerScope) (*Tariff, error)
	// GetDefaultByPartnerID Тариф по умолчанию партнёра
	GetDefaultByPartnerID(ctx context.Context, partnerID int64) (*Tariff, error)
	// Paginated Страница по фильтру; скоуп — полем Search.Scope, сортировка — новые первыми
	Paginated(ctx context.Context, search *Search) (*Paginated, error)
	Create(ctx context.Context, tariff *Tariff) (*Tariff, error)
	// Update Тариф после изменения
	Update(ctx context.Context, id int64, patch *Patch) (*Tariff, error)
	// MakeDefault Переход «тариф по умолчанию» условным UPDATE (активный, ещё не по умолчанию); 0 строк — ErrTariffStateChanged,
	// второй тариф по умолчанию у партнёра (уникальный индекс) — ErrDefaultTariffTaken
	MakeDefault(ctx context.Context, id int64) error
	// UnsetDefault Снятие флага условным UPDATE; 0 строк — ErrTariffStateChanged
	UnsetDefault(ctx context.Context, id int64) error
	// Deactivate Переход «отключён» условным UPDATE (активный); 0 строк — ErrTariffStateChanged
	Deactivate(ctx context.Context, id int64) error
}

// PriceLimitRepository Лимиты цен из внешнего реестра; лимит не задан — nil, nil
type PriceLimitRepository interface {
	GetByPartnerID(ctx context.Context, partnerID int64) (*PriceLimit, error)
}
