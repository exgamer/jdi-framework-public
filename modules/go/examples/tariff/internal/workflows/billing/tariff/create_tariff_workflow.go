package tariff

import (
	"context"
	"fmt"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	partnerdomain "example.com/parking-service/internal/domains/identity/partner"
	"example.com/parking-service/pkg/apperror"
)

func NewCreateTariffWorkflow(
	tariffRepository tariffdomain.Repository,
	partnerRepository partnerdomain.Repository,
	priceLimitRepository tariffdomain.PriceLimitRepository,
) *CreateTariffWorkflow {
	return &CreateTariffWorkflow{
		tariffRepository:     tariffRepository,
		partnerRepository:    partnerRepository,
		priceLimitRepository: priceLimitRepository,
	}
}

// CreateTariffWorkflow Создание тарифа активному партнёру в его валюте с ценой в пределах лимита внешнего реестра
//
// Author: First Last <name@example.com>
type CreateTariffWorkflow struct {
	tariffRepository     tariffdomain.Repository
	partnerRepository    partnerdomain.Repository
	priceLimitRepository tariffdomain.PriceLimitRepository
}

// Exec Нарушение правил — ошибка по полям без записи; партнёр не найден или отключён — 422 по partner_id
func (w *CreateTariffWorkflow) Exec(ctx context.Context, params *CreateTariffParams) (*tariffdomain.Tariff, error) {
	tariff := tariffdomain.NewTariff(tariffdomain.Tariff{
		PartnerID:    params.PartnerID,
		Name:         params.Name,
		Currency:     params.Currency,
		GraceMinutes: params.GraceMinutes,
		Price:        params.Price,
	})

	if err := tariffdomain.ValidateTariff(tariff); err != nil {
		return nil, err
	}

	partner, err := w.partnerRepository.GetByID(ctx, params.PartnerID)
	if err != nil {
		return nil, err
	}

	if partner == nil {
		return nil, fieldError("partner_id", "партнёр не найден")
	}

	if !partner.IsActive {
		return nil, fieldError("partner_id", "партнёр отключён")
	}

	if tariff.Currency != partner.Currency {
		return nil, fieldError("currency", fmt.Sprintf("валюта тарифа должна совпадать с валютой партнёра (%s)", partner.Currency))
	}

	limit, err := w.priceLimitRepository.GetByPartnerID(ctx, params.PartnerID)
	if err != nil {
		return nil, err
	}

	// Реестр не задал лимит — цена не ограничена
	if limit != nil && tariff.Price > limit.MaxPrice {
		return nil, fieldError("price", fmt.Sprintf("цена выше лимита партнёра (%d)", limit.MaxPrice))
	}

	return w.tariffRepository.Create(ctx, tariff)
}

func fieldError(field, message string) error {
	return apperror.Validation(map[string]string{field: message})
}
