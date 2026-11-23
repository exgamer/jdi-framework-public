package partner

import (
	"context"
	"database/sql"
	"fmt"

	partnerdomain "example.com/parking-service/internal/domains/identity/partner"
	"example.com/parking-service/pkg/sqldb"
)

func NewRepository(db *sql.DB) *Repository {
	return &Repository{db: db}
}

// Repository Партнёры из identity.partners, только чтение; не найден — nil, nil
//
// Author: First Last <name@example.com>
type Repository struct {
	db sqldb.Querier
}

func (r *Repository) GetByID(ctx context.Context, id int64) (*partnerdomain.Partner, error) {
	var row partnerRow

	found, err := sqldb.QueryRow(ctx, r.db, `
		SELECT id, is_active, currency
		FROM identity.partners
		WHERE id = $1`,
		[]any{id},
		&row.ID, &row.IsActive, &row.Currency,
	)
	if err != nil {
		return nil, fmt.Errorf("get partner failed (partner_id=%d): %w", id, err)
	}

	if !found {
		return nil, nil
	}

	return rowToEntity(&row), nil
}
