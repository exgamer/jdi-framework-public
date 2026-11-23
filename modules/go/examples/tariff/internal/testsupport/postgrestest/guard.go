package postgrestest

import (
	"fmt"
	"strings"
	"unicode"

	"github.com/jackc/pgx/v5/pgconn"
)

// RequireTestDatabase Имя БД из DSN помечено как тестовое (слово test: tariff_test, test_tariff): обвязка пересоздаёт схему
// и очищает таблицы — рабочую или общую БД разработки она не трогает, даже если DSN указан по ошибке
func RequireTestDatabase(dsn string) error {
	config, err := pgconn.ParseConfig(dsn)
	if err != nil {
		return fmt.Errorf("TEST_DATABASE_URL не разобран: %w", err)
	}

	words := strings.FieldsFunc(strings.ToLower(config.Database), func(r rune) bool {
		return !unicode.IsLetter(r) && !unicode.IsDigit(r)
	})

	for _, word := range words {
		if word == testMark {
			return nil
		}
	}

	return fmt.Errorf("БД %q не помечена как тестовая (нужно слово %q в имени: tariff_test, test_tariff): "+
		"интеграционные тесты очищают таблицы", config.Database, testMark)
}
