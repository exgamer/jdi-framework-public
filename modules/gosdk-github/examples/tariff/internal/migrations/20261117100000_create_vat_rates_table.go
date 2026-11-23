package migrations

import (
	"github.com/exgamer/gosdk-db-core/pkg/migration"
	"gorm.io/gorm"
)

// migration20261117100000 Справочник ставок НДС; ставка — целые проценты, предел — и в БД
func migration20261117100000() *migration.Migration {
	return &migration.Migration{
		ID: "20261117100000_create_vat_rates_table",
		Migrate: func(tx *gorm.DB) error {
			return tx.Exec(`CREATE TABLE parking.vat_rates (
				id BIGSERIAL PRIMARY KEY,
				name VARCHAR(255) NOT NULL,
				percent SMALLINT NOT NULL CHECK (percent BETWEEN 0 AND 100),
				created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
				updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
				deleted_at TIMESTAMPTZ NULL
			)`).Error
		},
		Rollback: func(tx *gorm.DB) error {
			return tx.Exec(`DROP TABLE parking.vat_rates`).Error
		},
	}
}
