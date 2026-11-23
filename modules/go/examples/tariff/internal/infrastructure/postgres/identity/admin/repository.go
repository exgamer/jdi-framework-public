package admin

import (
	"context"
	"database/sql"
	"fmt"

	admindomain "example.com/parking-service/internal/domains/identity/admin"
	"example.com/parking-service/pkg/sqldb"
)

func NewRepository(db *sql.DB) *Repository {
	return &Repository{db: db}
}

// Repository Администраторы, их права и партнёры
//
// Author: First Last <name@example.com>
type Repository struct {
	db sqldb.Querier
}

func (r *Repository) GetByID(ctx context.Context, id int64) (*admindomain.Admin, error) {
	var row adminRow

	found, err := sqldb.QueryRow(ctx, r.db, `
		SELECT id, system_roles, revoked_at
		FROM identity.admins
		WHERE id = $1`,
		[]any{id},
		&row.ID, &row.SystemRoles, &row.RevokedAt,
	)
	if err != nil {
		return nil, fmt.Errorf("get admin failed (admin_id=%d): %w", id, err)
	}

	if !found {
		return nil, nil
	}

	return rowToEntity(&row)
}

func (r *Repository) GetPermissionNames(ctx context.Context, adminID int64) ([]string, error) {
	names, err := sqldb.QueryAll(ctx, r.db, `
		SELECT permission
		FROM identity.admin_permissions
		WHERE admin_id = $1
		ORDER BY permission`,
		[]any{adminID},
		scanString,
	)
	if err != nil {
		return nil, fmt.Errorf("get admin permissions failed (admin_id=%d): %w", adminID, err)
	}

	return names, nil
}

func (r *Repository) GetAllowedPartnerIDs(ctx context.Context, adminID int64) ([]int64, error) {
	ids, err := sqldb.QueryAll(ctx, r.db, `
		SELECT partner_id
		FROM identity.admin_partners
		WHERE admin_id = $1
		ORDER BY partner_id`,
		[]any{adminID},
		scanInt64,
	)
	if err != nil {
		return nil, fmt.Errorf("get admin partners failed (admin_id=%d): %w", adminID, err)
	}

	return ids, nil
}

func scanString(rows *sql.Rows) (string, error) {
	var value string

	if err := rows.Scan(&value); err != nil {
		return value, fmt.Errorf("scan string column: %w", err)
	}

	return value, nil
}

func scanInt64(rows *sql.Rows) (int64, error) {
	var value int64

	if err := rows.Scan(&value); err != nil {
		return value, fmt.Errorf("scan int64 column: %w", err)
	}

	return value, nil
}
