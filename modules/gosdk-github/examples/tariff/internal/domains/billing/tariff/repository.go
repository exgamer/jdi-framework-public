package tariff

import (
	"context"

	"github.com/exgamer/gosdk-db-core/pkg/query/pagination"
)

// Repository Тарифы в хранилище; скоуп парковок — у чтения, переходы состояния — условными UPDATE
//
// Author: First Last <name@example.com>
type Repository interface {
	// GetByID Чужой тариф — nil, nil. Скоуп парковок: GetByID — аргументом scope, Paginated — полем Search.Scope; All — все парковки, иначе — IDs, пустой IDs — ни одной; остальные методы работают по id/parkingID без скоупа
	GetByID(ctx context.Context, id uint, scope ParkingScope) (*Tariff, error)
	GetDefaultByParkingID(ctx context.Context, parkingID uint) (*Tariff, error)
	Paginated(ctx context.Context, search *Search) (*pagination.Paginated[Tariff], error)
	Create(ctx context.Context, tariff *Tariff) (*Tariff, error)
	// Update Тариф удалён или не существует — ErrTariffNotFound
	Update(ctx context.Context, id uint, patch *Patch) error
	// MakeDefault Переход «тариф по умолчанию» условным UPDATE (активный, не удалён, ещё не по умолчанию); 0 строк — ErrTariffStateChanged,
	// второй тариф по умолчанию у парковки (уникальный индекс, параллельная смена) — ErrDefaultTariffTaken
	MakeDefault(ctx context.Context, id uint) error
	// UnsetDefault Снятие флага условным UPDATE (не удалён, по умолчанию); 0 строк — ErrTariffStateChanged
	UnsetDefault(ctx context.Context, id uint) error
	// DeactivateByParkingID Переход «отключён» для активных тарифов парковки одним условным UPDATE; возвращает ID изменённых, уже неактивные не трогает
	DeactivateByParkingID(ctx context.Context, parkingID uint) ([]uint, error)
}

// CacheRepository Кеш тарифов по ID без скоупа парковок
type CacheRepository interface {
	GetByID(ctx context.Context, id uint) (*Tariff, error)
	Set(ctx context.Context, tariff *Tariff) error
	// Invalidate Сбрасывает тарифы одним вызовом; без ID — ничего
	Invalidate(ctx context.Context, ids ...uint) error
}

// PriceLimitRepository Лимиты цен из внешнего реестра парковок; лимит не задан — nil, nil
type PriceLimitRepository interface {
	GetByParkingID(ctx context.Context, parkingID uint) (*PriceLimit, error)
}
