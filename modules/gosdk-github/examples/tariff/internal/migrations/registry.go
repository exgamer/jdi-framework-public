package migrations

import "github.com/exgamer/gosdk-db-core/pkg/migration"

// All Миграции в порядке применения
func All() []*migration.Migration {
	return []*migration.Migration{
		migration20261020100000(),
		migration20261020100100(),
		migration20261020100200(),
		migration20261020100300(),
		migration20261117100000(),
	}
}
