package outboxtariffevent

import (
	"context"
	"fmt"
	"strconv"
	"time"

	"github.com/exgamer/gosdk-rabbit-core/pkg/rabbitmq"

	outboxdomain "example.com/parking-service/internal/domains/billing/outboxtariffevent"
)

func NewPublisher(publisher *rabbitmq.Publisher) *Publisher {
	return &Publisher{
		publisher: publisher,
		timeout:   publishTimeout,
	}
}

// Publisher Публикует событие тарифа с его routing key в exchange издателя из реестра SDK
//
// Author: First Last <name@example.com>
type Publisher struct {
	publisher metadataPublisher
	timeout   time.Duration
}

// Publish event_id — в теле и в метаданных, чтобы получатель отсекал повтор, не разбирая тело. Ожидание подтверждения брокера
// ограничено timeout (PublishWithMetaDataCtx, rabbit-core ≥ v1.2.0); correlation_id из ctx SDK ставит в метаданные сам
func (p *Publisher) Publish(ctx context.Context, event *outboxdomain.OutboxTariffEvent) error {
	ctx, cancel := context.WithTimeout(ctx, p.timeout)
	defer cancel()

	metadata := map[string]string{"event_id": strconv.FormatUint(uint64(event.ID), 10)}

	// Таймаут: подтверждение могло прийти позже — событие уйдёт повтором ещё раз, получатель отсекает дубль по event_id
	err := p.publisher.PublishWithMetaDataCtx(ctx, event.RoutingKey, metadata, entityToMessage(event))
	if err != nil {
		return fmt.Errorf("publish tariff event failed (outbox_id=%d): %w", event.ID, err)
	}

	return nil
}
