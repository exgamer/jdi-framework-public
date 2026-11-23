package admin

import (
	"database/sql"
	"strings"
	"testing"
	"time"
)

func TestRowToEntity_DecodesRolesAndRevocation(t *testing.T) {
	admin, err := rowToEntity(&adminRow{ID: 1, SystemRoles: []byte(`["super-admin"]`), RevokedAt: sql.NullTime{Time: time.Now(), Valid: true}})
	if err != nil {
		t.Fatal(err)
	}

	if !admin.IsSuperAdmin() || admin.RevokedAt == nil {
		t.Fatalf("mapped: %+v", admin)
	}

	empty, err := rowToEntity(&adminRow{ID: 2})
	if err != nil || empty.SystemRoles == nil || empty.RevokedAt != nil {
		t.Fatalf("empty roles: %+v %v", empty, err)
	}

	if _, err := rowToEntity(&adminRow{ID: 3, SystemRoles: []byte(`{`)}); err == nil || !strings.Contains(err.Error(), "admin_id=3") {
		t.Fatalf("broken roles: %v", err)
	}

	if nilAdmin, err := rowToEntity(nil); nilAdmin != nil || err != nil {
		t.Fatal("nil row must map to nil")
	}
}
