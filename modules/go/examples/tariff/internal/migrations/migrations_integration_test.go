//go:build integration

package migrations

import (
	"os"
	"testing"
	"time"

	"example.com/parking-service/pkg/sqldb"
)

// TestUpDownUp Каждый откат проходит, повторная выкатка восстанавливает схему; повторный Up ничего не применяет
func TestUpDownUp(t *testing.T) {
	dsn := os.Getenv("TEST_DATABASE_URL")
	if dsn == "" {
		t.Skip("TEST_DATABASE_URL не задан: интеграционный тест нужен с отдельной тестовой БД")
	}

	db, err := sqldb.Open(t.Context(), sqldb.Settings{DSN: dsn, MaxOpenConns: 2, MaxIdleConns: 1, ConnMaxLifetime: time.Minute})
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	all, err := load()
	if err != nil {
		t.Fatal(err)
	}

	if _, err := Up(t.Context(), db); err != nil {
		t.Fatal(err)
	}

	for range all {
		if _, err := Down(t.Context(), db); err != nil {
			t.Fatal(err)
		}
	}

	if version, err := Down(t.Context(), db); err != nil || version != "" {
		t.Fatalf("nothing to roll back: %q, %v", version, err)
	}

	applied, err := Up(t.Context(), db)
	if err != nil || len(applied) != len(all) {
		t.Fatalf("applied %v, %v", applied, err)
	}

	again, err := Up(t.Context(), db)
	if err != nil || len(again) != 0 {
		t.Fatalf("second up applied %v, %v", again, err)
	}
}
