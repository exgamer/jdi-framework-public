package tariff

import (
	"errors"
	"fmt"
	"testing"

	"github.com/jackc/pgx/v5/pgconn"
)

func TestIsDefaultTariffTaken(t *testing.T) {
	cases := map[string]struct {
		err  error
		want bool
	}{
		"own index":    {&pgconn.PgError{Code: sqlStateUniqueViolation, ConstraintName: defaultTariffUniqueIndex}, true},
		"wrapped":      {fmt.Errorf("exec: %w", &pgconn.PgError{Code: sqlStateUniqueViolation, ConstraintName: defaultTariffUniqueIndex}), true},
		"other index":  {&pgconn.PgError{Code: sqlStateUniqueViolation, ConstraintName: "tariffs_pkey"}, false},
		"other state":  {&pgconn.PgError{Code: "23503", ConstraintName: defaultTariffUniqueIndex}, false},
		"not postgres": {errors.New("connection reset"), false},
		"no error":     {nil, false},
	}

	for name, tc := range cases {
		if got := isDefaultTariffTaken(tc.err); got != tc.want {
			t.Errorf("%s: got %v, want %v", name, got, tc.want)
		}
	}
}

func TestRowToEntityNil(t *testing.T) {
	if rowToEntity(nil) != nil {
		t.Fatal("nil row must map to nil")
	}
}
