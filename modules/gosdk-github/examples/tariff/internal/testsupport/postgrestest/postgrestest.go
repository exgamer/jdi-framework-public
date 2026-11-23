//go:build integration

// Package postgrestest БД для интеграционных тестов: TEST_DATABASE_URL, исходная схема сервиса, миграции примера, пустые таблицы
package postgrestest

import (
	"context"
	"os"
	"testing"

	postgresapp "github.com/exgamer/gosdk-postgres-core/pkg/app"
	"gorm.io/driver/postgres"
	"gorm.io/gorm"
	"gorm.io/gorm/logger"

	"example.com/parking-service/internal/migrations"
)

// Open БД с исходной схемой, применёнными миграциями и пустыми таблицами; без TEST_DATABASE_URL тест пропускается
func Open(t *testing.T) *gorm.DB {
	t.Helper()

	dsn := os.Getenv("TEST_DATABASE_URL")
	if dsn == "" {
		t.Skip("TEST_DATABASE_URL не задан: интеграционный тест нужен с отдельной тестовой БД")
	}

	if err := RequireTestDatabase(dsn); err != nil {
		t.Fatal(err)
	}

	db, err := gorm.Open(postgres.Open(dsn), &gorm.Config{Logger: logger.Discard})
	if err != nil {
		t.Fatal(err)
	}

	sqlDB, err := db.DB()
	if err != nil {
		t.Fatal(err)
	}

	t.Cleanup(func() {
		if err := sqlDB.Close(); err != nil {
			t.Error(err)
		}
	})

	Exec(t, db, baseSchema)

	if err := postgresapp.NewMigrator(db, migrations.All()...).Up(); err != nil {
		t.Fatal(err)
	}

	Exec(t, db, `TRUNCATE parking.outbox_tariff_events, parking.tariffs, parking.parkings, parking.vat_rates RESTART IDENTITY CASCADE`)

	return db
}

// Exec Подготовка данных теста; ошибка — падение теста
func Exec(t *testing.T, db *gorm.DB, query string, args ...any) {
	t.Helper()

	if err := db.WithContext(context.WithoutCancel(t.Context())).Exec(query, args...).Error; err != nil {
		t.Fatalf("%s: %v", query, err)
	}
}
