package vatrate

import (
	"context"
	"errors"
	"fmt"
	"time"

	"gorm.io/gorm"

	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
)

func NewRepository(client *gorm.DB) *Repository {
	return &Repository{
		client: client,
	}
}

// Repository Ставки НДС в Postgres; удалённая — как отсутствующая
//
// Author: First Last <name@example.com>
type Repository struct {
	client *gorm.DB
}

func (r *Repository) GetByID(ctx context.Context, id uint) (*vatratedomain.VatRate, error) {
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()

	var model vatRate
	result := r.client.WithContext(ctx).
		Where("id = ?", id).
		Where("deleted_at IS NULL").
		First(&model)

	if errors.Is(result.Error, gorm.ErrRecordNotFound) {
		return nil, nil
	}

	if result.Error != nil {
		return nil, fmt.Errorf("get vat_rate failed (vat_rate_id=%d): %w", id, result.Error)
	}

	return modelToEntity(&model), nil
}

// Create created_at и updated_at пустые — их ставит GORM
func (r *Repository) Create(ctx context.Context, entity *vatratedomain.VatRate) (*vatratedomain.VatRate, error) {
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()

	model := entityToModel(entity)

	if err := r.client.WithContext(ctx).Create(model).Error; err != nil {
		return nil, fmt.Errorf("create vat_rate failed: %w", err)
	}

	return modelToEntity(model), nil
}
