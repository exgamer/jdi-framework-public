package admin

import (
	"encoding/json"
	"fmt"

	admindomain "example.com/parking-service/internal/domains/identity/admin"
)

func rowToEntity(row *adminRow) (*admindomain.Admin, error) {
	if row == nil {
		return nil, nil
	}

	roles := []string{}
	if len(row.SystemRoles) > 0 {
		if err := json.Unmarshal(row.SystemRoles, &roles); err != nil {
			return nil, fmt.Errorf("decode admin system roles failed (admin_id=%d): %w", row.ID, err)
		}
	}

	admin := &admindomain.Admin{ID: row.ID, SystemRoles: roles}
	if row.RevokedAt.Valid {
		admin.RevokedAt = &row.RevokedAt.Time
	}

	return admin, nil
}
