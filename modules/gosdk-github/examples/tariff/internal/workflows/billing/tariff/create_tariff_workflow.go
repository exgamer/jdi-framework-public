package tariff

import (
	"context"
	"fmt"

	"github.com/exgamer/gosdk-core/pkg/errorreporter"
	"github.com/exgamer/gosdk-core/pkg/exception"

	outboxdomain "example.com/parking-service/internal/domains/billing/outboxtariffevent"
	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	parkingdomain "example.com/parking-service/internal/domains/handbook/parking"
)

func NewCreateTariffWorkflow(
	txManager CreateTariffTxManager,
	parkingRepository parkingdomain.Repository,
	priceLimitRepository tariffdomain.PriceLimitRepository,
	tariffNotifier TariffNotifier,
	publishOutboxEventCommand *outboxdomain.PublishOutboxTariffEventCommand,
) *CreateTariffWorkflow {
	return &CreateTariffWorkflow{
		txManager:                 txManager,
		parkingRepository:         parkingRepository,
		priceLimitRepository:      priceLimitRepository,
		tariffNotifier:            tariffNotifier,
		publishOutboxEventCommand: publishOutboxEventCommand,
	}
}

// CreateTariffWorkflow Создание тарифа на активной парковке в её валюте с ценой в пределах лимита реестра парковок; о новом тарифе узнают партнёрский биллинг и брокер (tariff.created)
//
// Author: First Last <name@example.com>
type CreateTariffWorkflow struct {
	txManager                 CreateTariffTxManager
	parkingRepository         parkingdomain.Repository
	priceLimitRepository      tariffdomain.PriceLimitRepository
	tariffNotifier            TariffNotifier
	publishOutboxEventCommand *outboxdomain.PublishOutboxTariffEventCommand
}

// Exec Проверки — до транзакции (нарушение — 422 по полю, записи нет), тариф и событие outbox — в одной транзакции,
// уведомление партнёра и отправка события — после коммита
func (w *CreateTariffWorkflow) Exec(ctx context.Context, params *CreateTariffParams) (*tariffdomain.Tariff, error) {
	tariff := tariffdomain.NewTariff(tariffdomain.Tariff{
		ParkingID:    params.ParkingID,
		Name:         params.Name,
		Currency:     params.Currency,
		GraceMinutes: params.GraceMinutes,
		Price:        params.Price,
	})

	if fieldErrors := tariffdomain.ValidateTariff(tariff); len(fieldErrors) > 0 {
		return nil, exception.NewValidationException(fieldErrors, false)
	}

	if err := w.checkParking(ctx, tariff); err != nil {
		return nil, err
	}

	if err := w.checkPriceLimit(ctx, tariff); err != nil {
		return nil, err
	}

	created, outboxEvent, err := w.save(ctx, tariff)
	if err != nil {
		return nil, err
	}

	w.announce(ctx, created, outboxEvent)

	return created, nil
}

// checkParking Парковка есть, активна и в той же валюте, что тариф
func (w *CreateTariffWorkflow) checkParking(ctx context.Context, tariff *tariffdomain.Tariff) error {
	parking, err := w.parkingRepository.GetByID(ctx, tariff.ParkingID)
	if err != nil {
		return err
	}

	if parking == nil {
		return exception.NewValidationException(map[string]any{"parking_id": "парковка не найдена"}, false)
	}

	if !parking.IsActive {
		return exception.NewValidationException(map[string]any{"parking_id": "парковка отключена"}, false)
	}

	if tariff.Currency != parking.Currency {
		message := fmt.Sprintf("валюта тарифа должна совпадать с валютой парковки (%s)", parking.Currency)

		return exception.NewValidationException(map[string]any{"currency": message}, false)
	}

	return nil
}

// checkPriceLimit Цена не выше лимита парковки во внешнем реестре; реестр не задал лимит — цена не ограничена
func (w *CreateTariffWorkflow) checkPriceLimit(ctx context.Context, tariff *tariffdomain.Tariff) error {
	limit, err := w.priceLimitRepository.GetByParkingID(ctx, tariff.ParkingID)
	if err != nil {
		return err
	}

	if limit != nil && tariff.Price > limit.MaxPrice {
		message := fmt.Sprintf("цена выше лимита парковки в реестре парковок (%d)", limit.MaxPrice)

		return exception.NewValidationException(map[string]any{"price": message}, false)
	}

	return nil
}

// save Тариф и событие tariff.created в outbox — в одной транзакции.
// Парковку отключили до коммита — тариф останется активным: риск принят
func (w *CreateTariffWorkflow) save(
	ctx context.Context,
	tariff *tariffdomain.Tariff,
) (*tariffdomain.Tariff, *outboxdomain.OutboxTariffEvent, error) {
	var created *tariffdomain.Tariff
	var outboxEvent *outboxdomain.OutboxTariffEvent

	err := w.txManager.Exec(ctx, func(
		ctx context.Context,
		tariffRepository tariffdomain.Repository,
		outboxRepository outboxdomain.Repository,
	) error {
		saved, err := tariffRepository.Create(ctx, tariff)
		if err != nil {
			return err
		}

		event := outboxdomain.NewTariffCreatedEvent(outboxdomain.CreatedTariff{
			TariffID:     saved.ID,
			ParkingID:    saved.ParkingID,
			Name:         saved.Name,
			Currency:     saved.Currency,
			GraceMinutes: saved.GraceMinutes,
			Price:        saved.Price,
		})

		savedEvent, err := outboxRepository.Create(ctx, event)
		if err != nil {
			return err
		}

		created, outboxEvent = saved, savedEvent

		return nil
	})
	if err != nil {
		return nil, nil, err
	}

	return created, outboxEvent, nil
}

// announce После коммита: партнёрский биллинг и брокер. Тариф уже сохранён — уход клиента не отменяет уведомление
// и отправку события, их сбой не отменяет создание (событие ждёт повтора консольной командой)
func (w *CreateTariffWorkflow) announce(ctx context.Context, created *tariffdomain.Tariff, outboxEvent *outboxdomain.OutboxTariffEvent) {
	if err := w.tariffNotifier.NotifyCreated(context.WithoutCancel(ctx), created); err != nil {
		errorreporter.CaptureSoft(ctx, err, map[string]string{"component": "partnerbilling_tariffs"})
	}

	if err := w.publishOutboxEventCommand.Exec(context.WithoutCancel(ctx), outboxEvent.ID); err != nil {
		errorreporter.CaptureSoft(ctx, err, map[string]string{"component": "outboxtariffevent"})
	}
}
