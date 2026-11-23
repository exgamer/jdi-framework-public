package pricelimits

import (
	"context"
	"fmt"
	"net/http"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	"example.com/parking-service/pkg/httpclient"
)

func NewRepository(client *httpclient.Client) *Repository {
	return &Repository{client: client}
}

// Repository Лимиты цен реестра cityparking
//
// Author: First Last <name@example.com>
type Repository struct {
	client *httpclient.Client
}

func (r *Repository) GetByPartnerID(ctx context.Context, partnerID int64) (*tariffdomain.PriceLimit, error) {
	var response priceLimitResponse

	err := r.client.GetJSON(ctx, fmt.Sprintf("/api/v1/partners/%d/price-limit", partnerID), &response)
	// 404 — реестр не ограничивает цену партнёра
	if httpclient.IsStatus(err, http.StatusNotFound) {
		return nil, nil
	}

	if err != nil {
		return nil, fmt.Errorf("get cityparking price limit failed (partner_id=%d): %w", partnerID, err)
	}

	return priceLimitToEntity(&response.Data), nil
}
