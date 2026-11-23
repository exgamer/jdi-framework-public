package admin

import "database/sql"

// adminRow Строка identity.admins
type adminRow struct {
	ID int64
	// SystemRoles jsonb-массив системных ролей
	SystemRoles []byte
	RevokedAt   sql.NullTime
}
