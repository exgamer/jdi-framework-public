package tariff

import (
	"context"
	"errors"
)

func NewSetDefaultTariffCommand(repository Repository, txManager DefaultTariffTxManager) *SetDefaultTariffCommand {
	return &SetDefaultTariffCommand{
		repository: repository,
		txManager:  txManager,
	}
}

// SetDefaultTariffCommand Переход «тариф по умолчанию»: флаг переезжает с прежнего тарифа партнёра на этот
//
// Author: First Last <name@example.com>
type SetDefaultTariffCommand struct {
	repository Repository
	txManager  DefaultTariffTxManager
}

// Exec Нет или чужой — ErrTariffNotFound; отключённый — ErrTariffInactive; параллельная смена — ErrTariffStateChanged
// или ErrDefaultTariffTaken. Уже по умолчанию — тариф без записи
func (c *SetDefaultTariffCommand) Exec(ctx context.Context, id int64, scope PartnerScope) (*Tariff, error) {
	tariff, err := c.repository.GetByID(ctx, id, scope)
	if err != nil {
		return nil, err
	}

	if tariff == nil {
		return nil, ErrTariffNotFound
	}

	// Допустимость — раньше «уже по умолчанию»: отключённый с флагом — тоже 422
	if err := tariff.CanMakeDefault(); err != nil {
		return nil, err
	}

	if tariff.IsDefault() {
		return tariff, nil
	}

	if err := tariff.MakeDefault(); err != nil {
		return nil, err
	}

	previous, err := c.repository.GetDefaultByPartnerID(ctx, tariff.PartnerID)
	if err != nil {
		return nil, err
	}

	err = c.txManager.Exec(ctx, func(ctx context.Context, repository Repository) error {
		if previous != nil {
			// Прежний снят или отключён параллельно — флаг уже свободен, это не ошибка
			unsetErr := repository.UnsetDefault(ctx, previous.ID)
			if unsetErr != nil && !errors.Is(unsetErr, ErrTariffStateChanged) {
				return unsetErr
			}
		}

		return repository.MakeDefault(ctx, tariff.ID)
	})
	if err != nil {
		return nil, err
	}

	return tariff, nil
}
