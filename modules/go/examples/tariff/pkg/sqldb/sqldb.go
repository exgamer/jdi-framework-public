// Package sqldb Postgres через database/sql (драйвер pgx): пул с проверкой на старте, запросы с таймаутом, транзакция.
// Репозиторий пишет только свой SQL и сканирование строки
package sqldb

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"time"

	_ "github.com/jackc/pgx/v5/stdlib" // драйвер "pgx" для database/sql
)

const (
	// QueryTimeout Предел одного запроса
	QueryTimeout = 10 * time.Second
	// TxTimeout Предел транзакции целиком: соединение и блокировки строк не держатся дольше
	TxTimeout = 15 * time.Second
	// pingTimeout БД не ответила на старте — приложение не запускается
	pingTimeout = 5 * time.Second
)

// Querier Общее у *sql.DB и *sql.Tx: репозиторий работает и вне транзакции, и в ней
type Querier interface {
	ExecContext(ctx context.Context, query string, args ...any) (sql.Result, error)
	QueryContext(ctx context.Context, query string, args ...any) (*sql.Rows, error)
	QueryRowContext(ctx context.Context, query string, args ...any) *sql.Row
}

// Settings Настройки пула
type Settings struct {
	DSN          string
	MaxOpenConns int
	MaxIdleConns int
	// ConnMaxLifetime Соединение пересоздаётся: балансировщик и failover БД не держат старые навсегда
	ConnMaxLifetime time.Duration
}

// Open Пул с настройками и ping; ошибка ping — пул закрыт
func Open(ctx context.Context, settings Settings) (*sql.DB, error) {
	db, err := sql.Open("pgx", settings.DSN)
	if err != nil {
		return nil, fmt.Errorf("open database failed: %w", err)
	}

	db.SetMaxOpenConns(settings.MaxOpenConns)
	db.SetMaxIdleConns(settings.MaxIdleConns)
	db.SetConnMaxLifetime(settings.ConnMaxLifetime)

	ctx, cancel := context.WithTimeout(ctx, pingTimeout)
	defer cancel()

	if err := db.PingContext(ctx); err != nil {
		closeErr := db.Close()

		return nil, fmt.Errorf("ping database failed: %w", errors.Join(err, closeErr))
	}

	return db, nil
}

// QueryRow Одна строка в dest; строки нет — false, nil
func QueryRow(ctx context.Context, q Querier, query string, args []any, dest ...any) (bool, error) {
	ctx, cancel := context.WithTimeout(ctx, QueryTimeout)
	defer cancel()

	err := q.QueryRowContext(ctx, query, args...).Scan(dest...)
	if errors.Is(err, sql.ErrNoRows) {
		return false, nil
	}

	if err != nil {
		return false, err
	}

	return true, nil
}

// QueryAll Все строки результата, каждая — через scan; нет строк — пустой слайс
func QueryAll[T any](ctx context.Context, q Querier, query string, args []any, scan func(*sql.Rows) (T, error)) ([]T, error) {
	ctx, cancel := context.WithTimeout(ctx, QueryTimeout)
	defer cancel()

	rows, err := q.QueryContext(ctx, query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	items := []T{}

	for rows.Next() {
		item, err := scan(rows)
		if err != nil {
			return nil, err
		}

		items = append(items, item)
	}

	return items, rows.Err()
}

// Exec Число изменённых строк
func Exec(ctx context.Context, q Querier, query string, args ...any) (int64, error) {
	ctx, cancel := context.WithTimeout(ctx, QueryTimeout)
	defer cancel()

	result, err := q.ExecContext(ctx, query, args...)
	if err != nil {
		return 0, err
	}

	return result.RowsAffected()
}

// RunInTx fn получает транзакцию и контекст с её таймаутом; ошибка fn — откат и та же ошибка, иначе — коммит
func RunInTx(ctx context.Context, db *sql.DB, fn func(ctx context.Context, tx *sql.Tx) error) error {
	ctx, cancel := context.WithTimeout(ctx, TxTimeout)
	defer cancel()

	tx, err := db.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("begin transaction failed: %w", err)
	}

	if err := fn(ctx, tx); err != nil {
		if rollbackErr := tx.Rollback(); rollbackErr != nil {
			return errors.Join(err, fmt.Errorf("rollback transaction failed: %w", rollbackErr))
		}

		return err
	}

	if err := tx.Commit(); err != nil {
		return fmt.Errorf("commit transaction failed: %w", err)
	}

	return nil
}
