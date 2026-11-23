package tariff

import (
	"context"
	"database/sql"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	"example.com/parking-service/pkg/sqldb"
)

func NewTxManager(db *sql.DB) *TxManager {
	return &TxManager{db: db}
}

// TxManager Транзакция над тарифами: репозиторий в fn пишет в неё; ошибка fn — откат
//
// Author: First Last <name@example.com>
type TxManager struct {
	db *sql.DB
}

func (m *TxManager) Exec(ctx context.Context, fn func(ctx context.Context, repository tariffdomain.Repository) error) error {
	return sqldb.RunInTx(ctx, m.db, func(ctx context.Context, tx *sql.Tx) error {
		return fn(ctx, &Repository{db: tx})
	})
}
