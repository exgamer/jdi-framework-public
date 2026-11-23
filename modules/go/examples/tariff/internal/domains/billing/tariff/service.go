package tariff

import "context"

func NewService(repository Repository) *Service {
	return &Service{repository: repository}
}

// Service Чтение и правка тарифов в границах скоупа партнёров
//
// Author: First Last <name@example.com>
type Service struct {
	repository Repository
}

// GetByID Нет или чужой — ErrTariffNotFound
func (s *Service) GetByID(ctx context.Context, id int64, scope PartnerScope) (*Tariff, error) {
	tariff, err := s.repository.GetByID(ctx, id, scope)
	if err != nil {
		return nil, err
	}

	if tariff == nil {
		return nil, ErrTariffNotFound
	}

	return tariff, nil
}

func (s *Service) Paginated(ctx context.Context, search *Search) (*Paginated, error) {
	return s.repository.Paginated(ctx, search)
}

// Update Нарушение инвариантов патча — ошибка по полям без записи; нет или чужой — ErrTariffNotFound
func (s *Service) Update(ctx context.Context, id int64, scope PartnerScope, patch *Patch) (*Tariff, error) {
	if err := ValidatePatch(patch); err != nil {
		return nil, err
	}

	tariff, err := s.repository.GetByID(ctx, id, scope)
	if err != nil {
		return nil, err
	}

	if tariff == nil {
		return nil, ErrTariffNotFound
	}

	updated, err := s.repository.Update(ctx, tariff.ID, patch)
	if err != nil {
		return nil, err
	}

	if updated == nil {
		return nil, ErrTariffNotFound
	}

	return updated, nil
}
