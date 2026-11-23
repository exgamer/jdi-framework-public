package config

import (
	"strings"
	"testing"
	"time"
)

func TestEnvReportsEveryProblemAtOnce(t *testing.T) {
	values := map[string]string{
		"BASE_URL": "ftp://registry",
		"TIMEOUT":  "-5",
	}

	env := New(func(name string) string { return values[name] })
	env.String("DATABASE_URL")
	env.URL("BASE_URL")
	env.Seconds("TIMEOUT")

	err := env.Err()
	for _, name := range []string{"DATABASE_URL", "BASE_URL", "TIMEOUT"} {
		if err == nil || !strings.Contains(err.Error(), name) {
			t.Errorf("%s not reported: %v", name, err)
		}
	}
}

func TestEnvValuesAndFallbacks(t *testing.T) {
	values := map[string]string{
		"BASE_URL": "https://registry.local/",
		"TIMEOUT":  "5",
		"LEEWAY":   "0",
	}

	env := New(func(name string) string { return values[name] })

	if got := env.URL("BASE_URL"); got != "https://registry.local" {
		t.Errorf("URL: %q", got)
	}

	if got := env.Seconds("TIMEOUT"); got != 5*time.Second {
		t.Errorf("Seconds: %v", got)
	}

	if got := env.SecondsOr("LEEWAY", 30*time.Second); got != 0 {
		t.Errorf("SecondsOr explicit 0: %v", got)
	}

	if got := env.StringOr("HTTP_ADDR", ":8080"); got != ":8080" {
		t.Errorf("StringOr: %q", got)
	}

	if got := env.IntOr("MAX_CONNS", 20); got != 20 {
		t.Errorf("IntOr: %d", got)
	}

	if env.BoolOr("SWAGGER_ENABLED", false) {
		t.Error("BoolOr fallback")
	}

	if err := env.Err(); err != nil {
		t.Fatal(err)
	}
}
