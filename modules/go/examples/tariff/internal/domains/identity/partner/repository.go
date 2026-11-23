package partner

import "context"

// Repository Партнёры; не найден — nil, nil
//
// Author: First Last <name@example.com>
type Repository interface {
	GetByID(ctx context.Context, id int64) (*Partner, error)
}
