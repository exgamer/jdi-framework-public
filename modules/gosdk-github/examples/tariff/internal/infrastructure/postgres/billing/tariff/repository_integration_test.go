//go:build integration

package tariff

import (
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
	"gorm.io/gorm"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	"example.com/parking-service/internal/testsupport/postgrestest"
)

// newRepository Парковка 7 (KZT) и пустая таблица тарифов
func newRepository(t *testing.T) (*Repository, *gorm.DB) {
	t.Helper()

	db := postgrestest.Open(t)
	postgrestest.Exec(t, db, `INSERT INTO parking.parkings (id, currency) VALUES (7, 'KZT')`)

	return NewRepository(db), db
}

func createTariff(t *testing.T, repository *Repository, name string) *tariffdomain.Tariff {
	t.Helper()

	created, err := repository.Create(t.Context(), tariffdomain.NewTariff(tariffdomain.Tariff{ParkingID: 7, Name: name, Currency: "KZT", Price: 100}))
	require.NoError(t, err)

	return created
}

// TestRepository_MakeDefault_ConditionalUpdate Переход пишется только из допустимого состояния: отключённый, удалённый
// и уже назначенный тариф — 0 строк, ErrTariffStateChanged, флаг в БД не меняется
func TestRepository_MakeDefault_ConditionalUpdate(t *testing.T) {
	repository, db := newRepository(t)
	ctx := t.Context()

	active := createTariff(t, repository, "Активный")
	inactive := createTariff(t, repository, "Отключённый")
	deleted := createTariff(t, repository, "Удалённый")

	postgrestest.Exec(t, db, `UPDATE parking.tariffs SET is_active = FALSE WHERE id = ?`, inactive.ID)
	postgrestest.Exec(t, db, `UPDATE parking.tariffs SET deleted_at = now() WHERE id = ?`, deleted.ID)

	require.NoError(t, repository.MakeDefault(ctx, active.ID))
	require.ErrorIs(t, repository.MakeDefault(ctx, active.ID), tariffdomain.ErrTariffStateChanged, "уже по умолчанию")
	require.ErrorIs(t, repository.MakeDefault(ctx, inactive.ID), tariffdomain.ErrTariffStateChanged, "отключённый")
	require.ErrorIs(t, repository.MakeDefault(ctx, deleted.ID), tariffdomain.ErrTariffStateChanged, "удалённый")

	stored, err := repository.GetByID(ctx, inactive.ID, tariffdomain.ParkingScope{All: true})
	require.NoError(t, err)
	assert.False(t, stored.IsDefault())
}

// TestRepository_MakeDefault_SecondDefaultIsTaken Второй тариф по умолчанию той же парковки не даёт поставить частичный
// уникальный индекс: 23505 по нему — ErrDefaultTariffTaken; после снятия флага у первого — назначается
func TestRepository_MakeDefault_SecondDefaultIsTaken(t *testing.T) {
	repository, _ := newRepository(t)
	ctx := t.Context()

	first := createTariff(t, repository, "Первый")
	second := createTariff(t, repository, "Второй")

	require.NoError(t, repository.MakeDefault(ctx, first.ID))
	require.ErrorIs(t, repository.MakeDefault(ctx, second.ID), tariffdomain.ErrDefaultTariffTaken)

	require.NoError(t, repository.UnsetDefault(ctx, first.ID))
	require.ErrorIs(t, repository.UnsetDefault(ctx, first.ID), tariffdomain.ErrTariffStateChanged, "флаг уже снят")
	require.NoError(t, repository.MakeDefault(ctx, second.ID))

	current, err := repository.GetDefaultByParkingID(ctx, 7)
	require.NoError(t, err)
	assert.Equal(t, second.ID, current.ID)
}
