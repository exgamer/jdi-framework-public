package errorreport

import (
	"bytes"
	"context"
	"errors"
	"log/slog"
	"strings"
	"testing"
)

func TestLogReporter(t *testing.T) {
	var out bytes.Buffer

	NewLogReporter(slog.New(slog.NewJSONHandler(&out, nil))).Report(context.Background(), errors.New("db down"), "http")

	for _, want := range []string{`"error_report":true`, `"component":"http"`, `"error":"db down"`, `"level":"ERROR"`} {
		if !strings.Contains(out.String(), want) {
			t.Errorf("no %s in %s", want, out.String())
		}
	}
}
