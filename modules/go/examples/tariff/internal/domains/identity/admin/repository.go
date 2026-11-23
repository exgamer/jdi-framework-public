package admin

import "context"

// Repository Администраторы и их права; администратор не найден — nil, nil
//
// Author: First Last <name@example.com>
type Repository interface {
	GetByID(ctx context.Context, id int64) (*Admin, error)
	GetPermissionNames(ctx context.Context, adminID int64) ([]string, error)
	GetAllowedPartnerIDs(ctx context.Context, adminID int64) ([]int64, error)
}

// TokenVerifier Проверка подписи и стандартных claims JWT в памяти
type TokenVerifier interface {
	Verify(rawToken string) (*TokenClaims, error)
}
