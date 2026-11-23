package tariff

import (
	"context"
	"database/sql"
	"errors"
	"fmt"

	"github.com/jackc/pgx/v5/pgconn"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	"example.com/parking-service/pkg/sqldb"
)

const (
	// defaultTariffUniqueIndex Один тариф по умолчанию на партнёра (миграция create_tariffs_table)
	defaultTariffUniqueIndex = "tariffs_partner_id_default_unique"
	// sqlStateUniqueViolation SQLSTATE нарушения уникальности
	sqlStateUniqueViolation = "23505"
)

func NewRepository(db *sql.DB) *Repository {
	return &Repository{db: db}
}

// Repository Тарифы в billing.tariffs; переходы состояния — условными UPDATE, второй тариф по умолчанию у партнёра ловит уникальный индекс
//
// Author: First Last <name@example.com>
type Repository struct {
	db sqldb.Querier
}

func (r *Repository) GetByID(ctx context.Context, id int64, scope tariffdomain.PartnerScope) (*tariffdomain.Tariff, error) {
	if scope.IsEmpty() {
		return nil, nil
	}

	var row tariffRow

	found, err := sqldb.QueryRow(ctx, r.db, `
		SELECT id, partner_id, name, currency, grace_minutes, price, is_default, is_active
		FROM billing.tariffs
		WHERE id = $1 AND ($2::boolean OR partner_id = ANY($3::bigint[]))`,
		[]any{id, scope.All, scope.IDs},
		&row.ID, &row.PartnerID, &row.Name, &row.Currency, &row.GraceMinutes, &row.Price, &row.IsDefault, &row.IsActive,
	)
	if err != nil {
		return nil, fmt.Errorf("get tariff failed (tariff_id=%d): %w", id, err)
	}

	if !found {
		return nil, nil
	}

	return rowToEntity(&row), nil
}

func (r *Repository) GetDefaultByPartnerID(ctx context.Context, partnerID int64) (*tariffdomain.Tariff, error) {
	var row tariffRow

	found, err := sqldb.QueryRow(ctx, r.db, `
		SELECT id, partner_id, name, currency, grace_minutes, price, is_default, is_active
		FROM billing.tariffs
		WHERE partner_id = $1 AND is_default`,
		[]any{partnerID},
		&row.ID, &row.PartnerID, &row.Name, &row.Currency, &row.GraceMinutes, &row.Price, &row.IsDefault, &row.IsActive,
	)
	if err != nil {
		return nil, fmt.Errorf("get default tariff failed (partner_id=%d): %w", partnerID, err)
	}

	if !found {
		return nil, nil
	}

	return rowToEntity(&row), nil
}

// Paginated Счётчик и страница — один вызов пагинации; пустой скоуп — пустая страница без запроса
func (r *Repository) Paginated(ctx context.Context, search *tariffdomain.Search) (*tariffdomain.Paginated, error) {
	if search.Scope.IsEmpty() {
		return &tariffdomain.Paginated{Items: []*tariffdomain.Tariff{}}, nil
	}

	var total int64

	_, err := sqldb.QueryRow(ctx, r.db, `
		SELECT count(*)
		FROM billing.tariffs
		WHERE ($1::boolean OR partner_id = ANY($2::bigint[]))
			AND ($3::bigint = 0 OR partner_id = $3::bigint)`,
		[]any{search.Scope.All, search.Scope.IDs, search.PartnerID},
		&total,
	)
	if err != nil {
		return nil, fmt.Errorf("count tariffs failed (partner_id=%d): %w", search.PartnerID, err)
	}

	rows, err := sqldb.QueryAll(ctx, r.db, `
		SELECT id, partner_id, name, currency, grace_minutes, price, is_default, is_active
		FROM billing.tariffs
		WHERE ($1::boolean OR partner_id = ANY($2::bigint[]))
			AND ($3::bigint = 0 OR partner_id = $3::bigint)
		ORDER BY id DESC
		LIMIT $4 OFFSET $5`,
		[]any{search.Scope.All, search.Scope.IDs, search.PartnerID, search.PerPage, (search.Page - 1) * search.PerPage},
		scanTariffRow,
	)
	if err != nil {
		return nil, fmt.Errorf("list tariffs failed (partner_id=%d, page=%d): %w", search.PartnerID, search.Page, err)
	}

	return &tariffdomain.Paginated{Items: rowsToEntities(rows), Total: total}, nil
}

func (r *Repository) Create(ctx context.Context, tariff *tariffdomain.Tariff) (*tariffdomain.Tariff, error) {
	var row tariffRow

	_, err := sqldb.QueryRow(ctx, r.db, `
		INSERT INTO billing.tariffs (partner_id, name, currency, grace_minutes, price, is_default, is_active)
		VALUES ($1, $2, $3, $4, $5, $6, $7)
		RETURNING id, partner_id, name, currency, grace_minutes, price, is_default, is_active`,
		[]any{tariff.PartnerID, tariff.Name, string(tariff.Currency), tariff.GraceMinutes, tariff.Price, tariff.IsDefault(), tariff.IsActive()},
		&row.ID, &row.PartnerID, &row.Name, &row.Currency, &row.GraceMinutes, &row.Price, &row.IsDefault, &row.IsActive,
	)
	if err != nil {
		return nil, fmt.Errorf("create tariff failed (partner_id=%d): %w", tariff.PartnerID, err)
	}

	return rowToEntity(&row), nil
}

// Update Не переданное поле патча (NULL) остаётся прежним; тариф не найден — nil, nil
func (r *Repository) Update(ctx context.Context, id int64, patch *tariffdomain.Patch) (*tariffdomain.Tariff, error) {
	var row tariffRow

	found, err := sqldb.QueryRow(ctx, r.db, `
		UPDATE billing.tariffs
		SET name = COALESCE($2::varchar, name),
			grace_minutes = COALESCE($3::integer, grace_minutes),
			updated_at = now()
		WHERE id = $1
		RETURNING id, partner_id, name, currency, grace_minutes, price, is_default, is_active`,
		[]any{id, patch.Name, patch.GraceMinutes},
		&row.ID, &row.PartnerID, &row.Name, &row.Currency, &row.GraceMinutes, &row.Price, &row.IsDefault, &row.IsActive,
	)
	if err != nil {
		return nil, fmt.Errorf("update tariff failed (tariff_id=%d): %w", id, err)
	}

	if !found {
		return nil, nil
	}

	return rowToEntity(&row), nil
}

func (r *Repository) MakeDefault(ctx context.Context, id int64) error {
	affected, err := sqldb.Exec(ctx, r.db, `
		UPDATE billing.tariffs
		SET is_default = TRUE, updated_at = now()
		WHERE id = $1 AND is_active AND NOT is_default`,
		id,
	)
	if isDefaultTariffTaken(err) {
		return tariffdomain.ErrDefaultTariffTaken
	}

	if err != nil {
		return fmt.Errorf("make default tariff failed (tariff_id=%d): %w", id, err)
	}

	return transitionResult(affected)
}

func (r *Repository) UnsetDefault(ctx context.Context, id int64) error {
	affected, err := sqldb.Exec(ctx, r.db, `
		UPDATE billing.tariffs
		SET is_default = FALSE, updated_at = now()
		WHERE id = $1 AND is_default`,
		id,
	)
	if err != nil {
		return fmt.Errorf("unset default tariff failed (tariff_id=%d): %w", id, err)
	}

	return transitionResult(affected)
}

func (r *Repository) Deactivate(ctx context.Context, id int64) error {
	affected, err := sqldb.Exec(ctx, r.db, `
		UPDATE billing.tariffs
		SET is_active = FALSE, is_default = FALSE, updated_at = now()
		WHERE id = $1 AND is_active`,
		id,
	)
	if err != nil {
		return fmt.Errorf("deactivate tariff failed (tariff_id=%d): %w", id, err)
	}

	return transitionResult(affected)
}

func scanTariffRow(rows *sql.Rows) (*tariffRow, error) {
	var row tariffRow

	if err := rows.Scan(&row.ID, &row.PartnerID, &row.Name, &row.Currency, &row.GraceMinutes, &row.Price, &row.IsDefault, &row.IsActive); err != nil {
		return nil, fmt.Errorf("scan tariff row: %w", err)
	}

	return &row, nil
}

// isDefaultTariffTaken Нарушен именно индекс тарифа по умолчанию; другие нарушения уникальности — обычная ошибка
func isDefaultTariffTaken(err error) bool {
	var pgErr *pgconn.PgError
	if !errors.As(err, &pgErr) {
		return false
	}

	return pgErr.Code == sqlStateUniqueViolation && pgErr.ConstraintName == defaultTariffUniqueIndex
}
