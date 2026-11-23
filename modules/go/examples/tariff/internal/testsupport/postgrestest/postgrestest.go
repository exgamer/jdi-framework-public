//go:build integration

// Package postgrestest БД для интеграционных тестов: TEST_DATABASE_URL, схема по миграциям, пустые таблицы
package postgrestest

import (
	"context"
	"database/sql"
	"os"
	"testing"
	"time"

	"example.com/parking-service/internal/migrations"
	"example.com/parking-service/pkg/sqldb"
)

// Open БД с применёнными миграциями и пустыми таблицами; без TEST_DATABASE_URL тест пропускается
func Open(t *testing.T) *sql.DB {
	t.Helper()

	dsn := os.Getenv("TEST_DATABASE_URL")
	if dsn == "" {
		t.Skip("TEST_DATABASE_URL не задан: интеграционный тест нужен с отдельной тестовой БД")
	}

	if err := RequireTestDatabase(dsn); err != nil {
		t.Fatal(err)
	}

	db, err := sqldb.Open(t.Context(), sqldb.Settings{DSN: dsn, MaxOpenConns: 5, MaxIdleConns: 1, ConnMaxLifetime: time.Minute})
	if err != nil {
		t.Fatal(err)
	}

	t.Cleanup(func() {
		if err := db.Close(); err != nil {
			t.Error(err)
		}
	})

	if _, err := migrations.Up(t.Context(), db); err != nil {
		t.Fatal(err)
	}

	Exec(t, db, `TRUNCATE billing.tariffs, identity.admin_partners, identity.admin_permissions, identity.admins, identity.partners RESTART IDENTITY CASCADE`)

	return db
}

// Exec Подготовка данных теста; ошибка — падение теста
func Exec(t *testing.T, db *sql.DB, query string, args ...any) {
	t.Helper()

	if _, err := db.ExecContext(context.WithoutCancel(t.Context()), query, args...); err != nil {
		t.Fatalf("%s: %v", query, err)
	}
}
