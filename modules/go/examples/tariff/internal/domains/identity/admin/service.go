package admin

import (
	"context"
	"fmt"
)

func NewService(verifier TokenVerifier, repository Repository, settings AuthSettings) *Service {
	return &Service{
		verifier:   verifier,
		repository: repository,
		settings:   settings,
	}
}

// Service Аутентификация администратора по JWT сервиса авторизации и загрузка его прав
//
// Author: First Last <name@example.com>
type Service struct {
	verifier   TokenVerifier
	repository Repository
	settings   AuthSettings
}

// Authenticate Актуальный администратор по токену с правами и партнёрами.
// Токен не принят — ErrInvalidToken или ErrUnauthorized; прочая ошибка — сбой хранилища
func (s *Service) Authenticate(ctx context.Context, rawToken string) (*Admin, error) {
	claims, err := s.verifier.Verify(rawToken)
	if err != nil {
		return nil, fmt.Errorf("%w: %w", ErrInvalidToken, err)
	}

	if claims.GuardName != s.settings.GuardName {
		return nil, fmt.Errorf("%w: guard %q is not accepted", ErrUnauthorized, claims.GuardName)
	}

	admin, err := s.repository.GetByID(ctx, claims.AdminID)
	if err != nil {
		return nil, err
	}

	if admin == nil || admin.RevokedAt != nil {
		return nil, fmt.Errorf("%w: admin not found or revoked (admin_id=%d)", ErrUnauthorized, claims.AdminID)
	}

	admin.Permissions, err = s.repository.GetPermissionNames(ctx, admin.ID)
	if err != nil {
		return nil, err
	}

	admin.AllowedPartnerIDs, err = s.repository.GetAllowedPartnerIDs(ctx, admin.ID)
	if err != nil {
		return nil, err
	}

	return admin, nil
}
