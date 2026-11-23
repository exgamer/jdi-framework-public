package postgrestest

import "testing"

func TestRequireTestDatabase_RefusesUnmarkedName(t *testing.T) {
	cases := map[string]bool{
		"postgres://u:p@127.0.0.1:5432/tariff_test?sslmode=disable": true,
		"postgres://u:p@127.0.0.1:5432/test_tariff":                 true,
		"host=127.0.0.1 dbname=test user=u":                         true,
		"postgres://u:p@127.0.0.1:5432/parking":                     false,
		"postgres://u:p@127.0.0.1:5432/contest":                     false,
		"postgres://u:p@127.0.0.1:5432/testing":                     false,
		"host=127.0.0.1 dbname=parking_prod user=u":                 false,
	}

	for dsn, allowed := range cases {
		if err := RequireTestDatabase(dsn); (err == nil) != allowed {
			t.Errorf("%s: got %v, allowed %v", dsn, err, allowed)
		}
	}
}
