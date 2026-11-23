package vatrate

import "context"

// Repository Ставки НДС — справочник без владельца, без скоупа
//
// Author: First Last <name@example.com>
type Repository interface {
	// GetByID Нет записи или удалена — nil, nil; справочник без владельца — без скоупа
	GetByID(ctx context.Context, id uint) (*VatRate, error)
	Create(ctx context.Context, vatRate *VatRate) (*VatRate, error)
}
