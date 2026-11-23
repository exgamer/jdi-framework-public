//go:build integration

package partner

import (
	"testing"

	"example.com/parking-service/internal/common"
	"example.com/parking-service/internal/testsupport/postgrestest"
)

func TestRepository_GetByID_MissingIsNil(t *testing.T) {
	db := postgrestest.Open(t)
	postgrestest.Exec(t, db, `INSERT INTO identity.partners (id, is_active, currency) VALUES (1, FALSE, 'USD')`)
	repository := NewRepository(db)

	partner, err := repository.GetByID(t.Context(), 1)
	if err != nil || partner == nil || partner.IsActive || partner.Currency != common.CurrencyUSD {
		t.Fatalf("partner %+v, %v", partner, err)
	}

	missing, err := repository.GetByID(t.Context(), 2)
	if err != nil || missing != nil {
		t.Fatalf("missing %+v, %v", missing, err)
	}
}
