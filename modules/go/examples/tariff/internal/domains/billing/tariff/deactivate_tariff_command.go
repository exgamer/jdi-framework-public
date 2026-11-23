package tariff

import "context"

func NewDeactivateTariffCommand(repository Repository) *DeactivateTariffCommand {
	return &DeactivateTariffCommand{repository: repository}
}

// DeactivateTariffCommand Переход «отключён»: тариф больше не применяется к новым стоянкам
//
// Author: First Last <name@example.com>
type DeactivateTariffCommand struct {
	repository Repository
}

// Exec Нет или чужой — ErrTariffNotFound; уже отключён — ErrTariffInactive; отключён параллельно — ErrTariffStateChanged
func (c *DeactivateTariffCommand) Exec(ctx context.Context, id int64, scope PartnerScope) (*Tariff, error) {
	tariff, err := c.repository.GetByID(ctx, id, scope)
	if err != nil {
		return nil, err
	}

	if tariff == nil {
		return nil, ErrTariffNotFound
	}

	if err := tariff.Deactivate(); err != nil {
		return nil, err
	}

	if err := c.repository.Deactivate(ctx, tariff.ID); err != nil {
		return nil, err
	}

	return tariff, nil
}
