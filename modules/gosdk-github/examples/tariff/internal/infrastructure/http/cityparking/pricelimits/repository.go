package pricelimits

import (
	"context"
	"fmt"
	"net/http"
	"time"

	"github.com/exgamer/gosdk-http-request-builder/pkg/builder"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
)

func NewRepository(baseURL string, timeout time.Duration) *Repository {
	return &Repository{
		baseURL: baseURL,
		timeout: timeout,
	}
}

// Repository Лимиты цен из HTTP API реестра парковок; 404 — лимит не задан
//
// Author: First Last <name@example.com>
type Repository struct {
	baseURL string
	timeout time.Duration
}

func (r *Repository) GetByParkingID(ctx context.Context, parkingID uint) (*tariffdomain.PriceLimit, error) {
	// Тело ответа с ошибкой бывает не JSON: без SetThrowUnmarshalError(false) сбой разбора скроет статус
	resp, err := builder.NewGetHttpRequestBuilder[builder.Response[priceLimit]](
		ctx,
		fmt.Sprintf("%s/api/v1/parkings/%d/price-limit", r.baseURL, parkingID),
	).
		SetRequestTimeout(r.timeout).
		SetThrowUnmarshalError(false).
		GetResult()
	if err != nil {
		return nil, fmt.Errorf("get cityparking price limit failed (parking_id=%d): %w", parkingID, err)
	}

	// 404 — реестр не ограничивает цену на этой парковке
	if resp.StatusCode == http.StatusNotFound {
		return nil, nil
	}

	if !resp.IsSuccess() || !resp.Result.Success {
		return nil, fmt.Errorf("get cityparking price limit failed (parking_id=%d): status %d", parkingID, resp.StatusCode)
	}

	return modelToEntity(&resp.Result.Data), nil
}
