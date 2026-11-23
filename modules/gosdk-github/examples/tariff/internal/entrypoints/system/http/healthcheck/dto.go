package healthcheck

import (
	"context"
	"fmt"
)

// Dependency Обязательная зависимость для readiness: недоступна — сервис не принимает трафик
type Dependency struct {
	Name  string
	Probe func(ctx context.Context) error
}

// check Проба с пределом времени; причина сбоя обёрнута с именем зависимости
func (d Dependency) check(ctx context.Context) error {
	ctx, cancel := context.WithTimeout(ctx, probeTimeout)
	defer cancel()

	if err := d.Probe(ctx); err != nil {
		return fmt.Errorf("%s unavailable: %w", d.Name, err)
	}

	return nil
}
