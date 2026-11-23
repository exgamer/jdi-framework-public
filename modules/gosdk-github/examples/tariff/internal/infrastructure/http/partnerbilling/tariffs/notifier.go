package tariffs

import (
	"context"
	"fmt"
	"time"

	"github.com/exgamer/gosdk-http-request-builder/pkg/builder"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
)

func NewNotifier(baseURL string, timeout time.Duration) *Notifier {
	return &Notifier{
		baseURL: baseURL,
		timeout: timeout,
	}
}

// Notifier Уведомление партнёрского биллинга о новом тарифе по HTTP; не-2xx — ошибка
//
// Author: First Last <name@example.com>
type Notifier struct {
	baseURL string
	timeout time.Duration
}

func (n *Notifier) NotifyCreated(ctx context.Context, entity *tariffdomain.Tariff) error {
	resp, err := builder.NewPostHttpRequestBuilder[struct{}](ctx, n.baseURL+"/api/v1/tariffs").
		SetJSONBody(entityToModel(entity)).
		SetRequestTimeout(n.timeout).
		SetThrowUnmarshalError(false).
		GetResult()
	if err != nil {
		return fmt.Errorf("notify partnerbilling tariff failed (tariff_id=%d): %w", entity.ID, err)
	}

	if !resp.IsSuccess() {
		return fmt.Errorf("notify partnerbilling tariff failed (tariff_id=%d): status %d", entity.ID, resp.StatusCode)
	}

	return nil
}
