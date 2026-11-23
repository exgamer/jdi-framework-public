package vatrate

import (
	"context"
	"errors"

	"github.com/exgamer/gosdk-core/pkg/exception"
)

func NewService(repository Repository) *Service {
	return &Service{
		repository: repository,
	}
}

// Service Чтение и создание ставок НДС; нет ставки — 404, нарушение инвариантов — 422
//
// Author: First Last <name@example.com>
type Service struct {
	repository Repository
}

// GetByID Нет ставки — 404
func (s *Service) GetByID(ctx context.Context, id uint) (*VatRate, error) {
	vatRate, err := s.repository.GetByID(ctx, id)
	if err != nil {
		return nil, err
	}

	if vatRate == nil {
		return nil, exception.NewNotFoundException(errors.New("ставка НДС не найдена"), false)
	}

	return vatRate, nil
}

// Create Нарушение инвариантов — 422
func (s *Service) Create(ctx context.Context, params *CreateParams) (*VatRate, error) {
	vatRate := &VatRate{
		Name:    params.Name,
		Percent: params.Percent,
	}

	if fieldErrors := ValidateVatRate(vatRate); len(fieldErrors) > 0 {
		return nil, exception.NewValidationException(fieldErrors, false)
	}

	return s.repository.Create(ctx, vatRate)
}
