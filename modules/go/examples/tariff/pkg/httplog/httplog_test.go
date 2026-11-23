package httplog

import (
	"bytes"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

type fakeResponse struct {
	errs []error
}

func (f *fakeResponse) InternalError(rw http.ResponseWriter, _ *http.Request, err error) {
	f.errs = append(f.errs, err)
	rw.WriteHeader(http.StatusInternalServerError)
}

func TestMiddlewareRecoversPanic(t *testing.T) {
	var logs bytes.Buffer

	reporter := &fakeResponse{}
	handler := Middleware(slog.New(slog.NewTextHandler(&logs, nil)), reporter)(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {
		panic("boom")
	}))

	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, "/admin/v1/tariffs", http.NoBody))

	if recorder.Code != http.StatusInternalServerError || strings.Contains(recorder.Body.String(), "boom") {
		t.Fatalf("response: %d %s", recorder.Code, recorder.Body.String())
	}

	if len(reporter.errs) != 1 || !strings.Contains(reporter.errs[0].Error(), "boom") {
		t.Fatalf("panic not reported: %v", reporter.errs)
	}

	if !strings.Contains(logs.String(), "status=500") {
		t.Fatalf("logs: %s", logs.String())
	}
}
