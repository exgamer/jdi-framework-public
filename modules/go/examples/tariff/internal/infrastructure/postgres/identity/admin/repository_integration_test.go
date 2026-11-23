//go:build integration

package admin

import (
	"slices"
	"testing"

	"example.com/parking-service/internal/testsupport/postgrestest"
)

func TestRepository_AdminPermissionsAndPartners(t *testing.T) {
	db := postgrestest.Open(t)
	postgrestest.Exec(t, db, `INSERT INTO identity.partners (id, currency) VALUES (1, 'KZT'), (2, 'KZT')`)
	postgrestest.Exec(t, db, `INSERT INTO identity.admins (id, system_roles) VALUES (7, '["super-admin"]')`)
	postgrestest.Exec(t, db, `INSERT INTO identity.admin_permissions (admin_id, permission) VALUES (7, 'parking.admin.tariffs.view')`)
	postgrestest.Exec(t, db, `INSERT INTO identity.admin_partners (admin_id, partner_id) VALUES (7, 2), (7, 1)`)
	repository := NewRepository(db)

	admin, err := repository.GetByID(t.Context(), 7)
	if err != nil || admin == nil || !admin.IsSuperAdmin() || admin.RevokedAt != nil {
		t.Fatalf("admin %+v, %v", admin, err)
	}

	permissions, err := repository.GetPermissionNames(t.Context(), 7)
	if err != nil || !slices.Equal(permissions, []string{"parking.admin.tariffs.view"}) {
		t.Fatalf("permissions %v, %v", permissions, err)
	}

	partners, err := repository.GetAllowedPartnerIDs(t.Context(), 7)
	if err != nil || !slices.Equal(partners, []int64{1, 2}) {
		t.Fatalf("partners %v, %v", partners, err)
	}

	missing, err := repository.GetByID(t.Context(), 8)
	if err != nil || missing != nil {
		t.Fatalf("missing %+v, %v", missing, err)
	}
}
