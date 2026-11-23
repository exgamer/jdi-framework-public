package healthcheck

import (
	"bytes"
	"context"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"example.com/parking-service/pkg/buildinfo"
	"example.com/parking-service/pkg/httpresponse"
)

type fakePinger struct {
	err error
}

func (f fakePinger) PingContext(context.Context) error {
	return f.err
}

type noReporter struct{}

func (noReporter) Report(context.Context, error, string) {}

func TestReady_DatabaseDownIs503(t *testing.T) {
	cases := map[string]struct {
		err  error
		want int
	}{
		"database up":   {nil, http.StatusOK},
		"database down": {errors.New("dial tcp 10.0.0.5:5432: refused"), http.StatusServiceUnavailable},
	}

	for name, tc := range cases {
		var logs bytes.Buffer

		logger := slog.New(slog.NewTextHandler(&logs, nil))
		mux := http.NewServeMux()
		SetRoutes(mux, NewHandler(fakePinger{err: tc.err}, buildinfo.Info{Version: "1.0.0"}, logger, httpresponse.NewWriter(logger, noReporter{})))

		recorder := httptest.NewRecorder()
		mux.ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, "/health/ready", http.NoBody))

		if recorder.Code != tc.want || strings.Contains(recorder.Body.String(), "10.0.0.5") {
			t.Errorf("%s: %d %s", name, recorder.Code, recorder.Body.String())
		}

		if tc.err != nil && !strings.Contains(logs.String(), "10.0.0.5") {
			t.Errorf("%s: cause not logged", name)
		}
	}
}

func TestLive_IgnoresDatabaseAndShowsVersion(t *testing.T) {
	logger := slog.New(slog.NewTextHandler(io.Discard, nil))
	mux := http.NewServeMux()
	SetRoutes(mux, NewHandler(fakePinger{err: errors.New("down")}, buildinfo.Info{Version: "1.0.0"}, logger, httpresponse.NewWriter(logger, noReporter{})))

	recorder := httptest.NewRecorder()
	mux.ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, "/health/live", http.NoBody))

	if recorder.Code != http.StatusOK || !strings.Contains(recorder.Body.String(), `"version":"1.0.0"`) {
		t.Fatalf("liveness must not depend on database and must show version: %d %s", recorder.Code, recorder.Body.String())
	}
}
