package parking

import "context"

// Repository Парковки справочника; нет или удалена — nil, nil
//
// Author: First Last <name@example.com>
type Repository interface {
	GetByID(ctx context.Context, id uint) (*Parking, error)
}
