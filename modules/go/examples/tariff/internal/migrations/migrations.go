// Package migrations Схема БД сервиса: SQL-файлы sql/{версия}_{что_делает}.{up,down}.sql, применение — Up и Down
package migrations

import (
	"context"
	"database/sql"
	"embed"
	"errors"
	"fmt"
	"io/fs"
	"slices"
	"strings"
)

//go:embed sql/*.sql
var files embed.FS

// lockKey Ключ advisory-блокировки: два одновременных запуска не применяют одну миграцию дважды
const lockKey = 4242_1027

// migration Пара файлов одной версии
type migration struct {
	// Version Имя файла без .up.sql: {YYYYMMDDHHMMSS}_{что_делает}
	Version string
	Up      string
	Down    string
}

// Up Применяет ещё не применённые миграции по порядку, каждую — в своей транзакции; возвращает применённые версии
func Up(ctx context.Context, db *sql.DB) ([]string, error) {
	all, err := load()
	if err != nil {
		return nil, err
	}

	var applied []string

	err = withLock(ctx, db, func(conn *sql.Conn) error {
		done, err := appliedVersions(ctx, conn)
		if err != nil {
			return err
		}

		for _, m := range all {
			if slices.Contains(done, m.Version) {
				continue
			}

			if err := apply(ctx, conn, m.Up, `INSERT INTO public.schema_migrations (version) VALUES ($1)`, m.Version); err != nil {
				return fmt.Errorf("migration up failed (version=%s): %w", m.Version, err)
			}

			applied = append(applied, m.Version)
		}

		return nil
	})

	return applied, err
}

// Down Откатывает последнюю применённую миграцию; нечего откатывать — пустая версия
func Down(ctx context.Context, db *sql.DB) (string, error) {
	all, err := load()
	if err != nil {
		return "", err
	}

	var rolledBack string

	err = withLock(ctx, db, func(conn *sql.Conn) error {
		done, err := appliedVersions(ctx, conn)
		if err != nil || len(done) == 0 {
			return err
		}

		last := done[len(done)-1]

		index := slices.IndexFunc(all, func(m migration) bool { return m.Version == last })
		if index < 0 {
			return fmt.Errorf("migration down failed: no files for applied version %s", last)
		}

		if err := apply(ctx, conn, all[index].Down, `DELETE FROM public.schema_migrations WHERE version = $1`, last); err != nil {
			return fmt.Errorf("migration down failed (version=%s): %w", last, err)
		}

		rolledBack = last

		return nil
	})

	return rolledBack, err
}

// load Миграции из встроенных файлов по возрастанию версии; у каждой — up и down
func load() ([]migration, error) {
	names, err := fs.Glob(files, "sql/*.up.sql")
	if err != nil {
		return nil, fmt.Errorf("list migrations failed: %w", err)
	}

	slices.Sort(names)

	all := make([]migration, 0, len(names))

	for _, name := range names {
		version := strings.TrimSuffix(strings.TrimPrefix(name, "sql/"), ".up.sql")

		up, err := files.ReadFile(name)
		if err != nil {
			return nil, fmt.Errorf("read migration failed (version=%s): %w", version, err)
		}

		down, err := files.ReadFile("sql/" + version + ".down.sql")
		if err != nil {
			return nil, fmt.Errorf("read migration rollback failed (version=%s): %w", version, err)
		}

		all = append(all, migration{Version: version, Up: string(up), Down: string(down)})
	}

	return all, nil
}

// withLock Одно соединение на весь прогон: advisory-блокировка держится соединением
func withLock(ctx context.Context, db *sql.DB, fn func(conn *sql.Conn) error) error {
	conn, err := db.Conn(ctx)
	if err != nil {
		return fmt.Errorf("migrations connection failed: %w", err)
	}
	defer conn.Close()

	if _, err := conn.ExecContext(ctx, `SELECT pg_advisory_lock($1)`, lockKey); err != nil {
		return fmt.Errorf("migrations lock failed: %w", err)
	}

	runErr := fn(conn)

	if _, err := conn.ExecContext(ctx, `SELECT pg_advisory_unlock($1)`, lockKey); err != nil {
		return errors.Join(runErr, fmt.Errorf("migrations unlock failed: %w", err))
	}

	return runErr
}

func appliedVersions(ctx context.Context, conn *sql.Conn) ([]string, error) {
	_, err := conn.ExecContext(ctx, `
		CREATE TABLE IF NOT EXISTS public.schema_migrations (
			version    varchar(255) PRIMARY KEY,
			applied_at timestamptz  NOT NULL DEFAULT now()
		)`)
	if err != nil {
		return nil, fmt.Errorf("create schema_migrations failed: %w", err)
	}

	rows, err := conn.QueryContext(ctx, `SELECT version FROM public.schema_migrations ORDER BY version`)
	if err != nil {
		return nil, fmt.Errorf("read schema_migrations failed: %w", err)
	}
	defer rows.Close()

	var versions []string

	for rows.Next() {
		var version string
		if err := rows.Scan(&version); err != nil {
			return nil, fmt.Errorf("read schema_migrations failed: %w", err)
		}

		versions = append(versions, version)
	}

	return versions, rows.Err()
}

// apply SQL миграции и отметка в schema_migrations — одной транзакцией: упавшая миграция не остаётся наполовину
func apply(ctx context.Context, conn *sql.Conn, script, mark, version string) error {
	tx, err := conn.BeginTx(ctx, nil)
	if err != nil {
		return err
	}

	if _, err := tx.ExecContext(ctx, script); err != nil {
		return errors.Join(err, tx.Rollback())
	}

	if _, err := tx.ExecContext(ctx, mark, version); err != nil {
		return errors.Join(err, tx.Rollback())
	}

	return tx.Commit()
}
