package main

import (
	"strings"
	"testing"
)

func TestLoadConfigRequiresSettings(t *testing.T) {
	_, err := loadConfig(func(string) string { return "" })

	for _, name := range []string{"DATABASE_URL", "JWT_PUBLIC_KEY_BASE64", "JWT_GUARD_NAME", "CITYPARKING_BASE_URL", "CITYPARKING_TIMEOUT_SECONDS"} {
		if err == nil || !strings.Contains(err.Error(), name) {
			t.Errorf("%s not reported: %v", name, err)
		}
	}
}

func TestLoadConfig(t *testing.T) {
	values := map[string]string{
		"DATABASE_URL":                "postgres://localhost/parking",
		"JWT_PUBLIC_KEY_BASE64":       "a2V5",
		"JWT_GUARD_NAME":              "admin-api",
		"CITYPARKING_BASE_URL":        "https://cityparking.local/",
		"CITYPARKING_TIMEOUT_SECONDS": "5",
	}

	cfg, err := loadConfig(func(name string) string { return values[name] })
	if err != nil {
		t.Fatal(err)
	}

	if cfg.HTTPAddr != ":8080" || cfg.CityparkingBaseURL != "https://cityparking.local" || cfg.Database.MaxOpenConns != 20 {
		t.Fatalf("config %+v", cfg)
	}
}
