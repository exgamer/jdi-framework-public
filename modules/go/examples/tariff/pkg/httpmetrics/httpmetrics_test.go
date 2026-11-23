package httpmetrics

import (
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestMiddlewareLabelsByRoutePattern(t *testing.T) {
	metrics := New()
	mux := http.NewServeMux()
	mux.HandleFunc("GET /admin/v1/tariffs/{id}", func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusNotFound)
	})

	handler := metrics.Middleware(mux)
	for _, path := range []string{"/admin/v1/tariffs/1", "/admin/v1/tariffs/2", "/unknown"} {
		handler.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest(http.MethodGet, path, http.NoBody))
	}

	recorder := httptest.NewRecorder()
	metrics.Handler().ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, "/metrics", http.NoBody))

	body, err := io.ReadAll(recorder.Body)
	if err != nil {
		t.Fatal(err)
	}

	for _, want := range []string{
		`http_requests_total{method="GET",route="GET /admin/v1/tariffs/{id}",status="404"} 2`,
		`route="unmatched"`,
	} {
		if !strings.Contains(string(body), want) {
			t.Errorf("no %s", want)
		}
	}

	if strings.Contains(string(body), "/admin/v1/tariffs/1") {
		t.Error("raw path in labels")
	}
}
