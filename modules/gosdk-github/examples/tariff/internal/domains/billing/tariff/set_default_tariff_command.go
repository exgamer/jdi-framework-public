package tariff

import (
	"context"
	"errors"

	"github.com/exgamer/gosdk-core/pkg/errorreporter"
	"github.com/exgamer/gosdk-core/pkg/exception"
)

func NewSetDefaultTariffCommand(cacheRepository CacheRepository, txManager DefaultTariffTxManager) *SetDefaultTariffCommand {
	return &SetDefaultTariffCommand{
		cacheRepository: cacheRepository,
		txManager:       txManager,
	}
}

// SetDefaultTariffCommand Переход «тариф по умолчанию»; прежний тариф по умолчанию той же парковки теряет флаг
//
// Author: First Last <name@example.com>
type SetDefaultTariffCommand struct {
	cacheRepository CacheRepository
	txManager       DefaultTariffTxManager
}

// Exec Чужой или удалённый тариф — 404; допустимость перехода — у сущности (CanMakeDefault, раньше проверки «уже по умолчанию»), отказ — 422.
// Поиск прежнего и снятие его флага — для обычного случая; от гонки защищают условный UPDATE (0 строк — 422) и уникальный индекс (ErrDefaultTariffTaken — 422), транзакция откатывается
func (c *SetDefaultTariffCommand) Exec(ctx context.Context, id uint, scope ParkingScope) error {
	var changedIDs []uint

	err := c.txManager.Exec(ctx, func(ctx context.Context, repository Repository) error {
		ids, err := c.moveDefault(ctx, repository, id, scope)
		changedIDs = ids

		return err
	})
	if err != nil {
		return refusalError(err)
	}

	if err := c.cacheRepository.Invalidate(ctx, changedIDs...); err != nil {
		errorreporter.CaptureSoft(ctx, err, map[string]string{"component": "tariff_cache"})
	}

	return nil
}

// moveDefault Шаги в транзакции: чтение со скоупом, допустимость, снятие флага у прежнего, флаг новому; результат — ID с изменённым флагом
func (c *SetDefaultTariffCommand) moveDefault(ctx context.Context, repository Repository, id uint, scope ParkingScope) ([]uint, error) {
	tariff, err := repository.GetByID(ctx, id, scope)
	if err != nil {
		return nil, err
	}

	if tariff == nil {
		return nil, exception.NewNotFoundException(errors.New("тариф не найден"), false)
	}

	// Допустимость — раньше «уже по умолчанию»: отключение парковки флаг не снимает, отключённый с флагом — тоже 422
	if err := tariff.CanMakeDefault(); err != nil {
		return nil, err
	}

	// Повтор запроса безопасен: тариф уже по умолчанию — записи нет
	if tariff.IsDefault() {
		return nil, nil
	}

	if err := tariff.MakeDefault(); err != nil {
		return nil, err
	}

	changedIDs, err := c.unsetPrevious(ctx, repository, tariff.ParkingID)
	if err != nil {
		return nil, err
	}

	if err := repository.MakeDefault(ctx, tariff.ID); err != nil {
		return nil, err
	}

	return append(changedIDs, tariff.ID), nil
}

// unsetPrevious Снимает флаг у прежнего тарифа по умолчанию парковки; прежнего нет — пусто
func (c *SetDefaultTariffCommand) unsetPrevious(ctx context.Context, repository Repository, parkingID uint) ([]uint, error) {
	previous, err := repository.GetDefaultByParkingID(ctx, parkingID)
	if err != nil || previous == nil {
		return nil, err
	}

	previous.UnsetDefault()

	// Прежний удалён или снят параллельно — снимать нечего; второй флаг не даст поставить уникальный индекс
	if err := repository.UnsetDefault(ctx, previous.ID); err != nil && !errors.Is(err, ErrTariffStateChanged) {
		return nil, err
	}

	return []uint{previous.ID}, nil
}

// refusalError Отказ перехода — 422 по id; прочие ошибки (404, сбой хранилища) — как есть
func refusalError(err error) error {
	switch {
	case errors.Is(err, ErrTariffInactive):
		return exception.NewValidationException(map[string]any{"id": "отключённый тариф нельзя сделать тарифом по умолчанию"}, false)
	case errors.Is(err, ErrDefaultTariffTaken):
		return exception.NewValidationException(map[string]any{"id": "тариф по умолчанию этой парковки только что изменён другим запросом, обновите данные и повторите"}, false)
	case errors.Is(err, ErrTariffStateChanged):
		// Тариф удалён, отключён или назначен между чтением и записью — условный UPDATE изменил 0 строк
		return exception.NewValidationException(map[string]any{"id": "состояние тарифа только что изменено другим запросом, обновите данные и повторите"}, false)
	default:
		return err
	}
}
