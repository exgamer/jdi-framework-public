package healthcheck

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	gosdkmiddleware "github.com/exgamer/gosdk-http-core/pkg/middleware"
	"github.com/gin-gonic/gin"
)

const testVersion = "1.4.2"

func available(context.Context) error {
	return nil
}

func unavailable(context.Context) error {
	return errors.New("connection refused")
}

// hanging Зависшая зависимость: отвечает только по истечении контекста пробы
func hanging(ctx context.Context) error {
	<-ctx.Done()

	return ctx.Err()
}

// TestHandler_Probes Liveness не смотрит на зависимости; readiness — 200, только если доступны все, зависшая — 503 по таймауту;
// ответ 200 обеих проб — с версией сборки
func TestHandler_Probes(t *testing.T) {
	gin.SetMode(gin.TestMode)

	cases := []struct {
		name   string
		target string
		probes []func(context.Context) error
		want   int
	}{
		{"liveness with unavailable dependency", "/liveness", []func(context.Context) error{unavailable}, http.StatusOK},
		{"readiness all available", "/readiness", []func(context.Context) error{available, available}, http.StatusOK},
		{"readiness one unavailable", "/readiness", []func(context.Context) error{available, unavailable}, http.StatusServiceUnavailable},
		{"readiness hanging dependency", "/readiness", []func(context.Context) error{hanging}, http.StatusServiceUnavailable},
	}

	for _, tc := range cases {
		dependencies := make([]Dependency, 0, len(tc.probes))
		for _, p := range tc.probes {
			dependencies = append(dependencies, Dependency{Name: "dependency", Probe: p})
		}

		handler := NewHandler(testVersion, dependencies...)

		r := gin.New()
		r.Use(gosdkmiddleware.FormattedResponseMiddleware())
		r.GET("/liveness", handler.Live())
		r.GET("/readiness", handler.Ready())

		w := httptest.NewRecorder()
		r.ServeHTTP(w, httptest.NewRequest(http.MethodGet, tc.target, nil))

		if w.Code != tc.want {
			t.Fatalf("%s: got %d, want %d", tc.name, w.Code, tc.want)
		}

		if tc.want == http.StatusOK && !strings.Contains(w.Body.String(), `"version":"`+testVersion+`"`) {
			t.Fatalf("%s: no build version in %s", tc.name, w.Body.String())
		}
	}
}

// TestHandler_ReadyHidesCause Причина сбоя — в лог, в ответ пробы — общий текст без адресов и текста драйвера
func TestHandler_ReadyHidesCause(t *testing.T) {
	gin.SetMode(gin.TestMode)

	handler := NewHandler(testVersion, Dependency{Name: "postgres", Probe: unavailable})

	r := gin.New()
	r.Use(gosdkmiddleware.FormattedResponseMiddleware())
	r.GET("/readiness", handler.Ready())

	w := httptest.NewRecorder()
	r.ServeHTTP(w, httptest.NewRequest(http.MethodGet, "/readiness", nil))

	if w.Code != http.StatusServiceUnavailable {
		t.Fatalf("got %d, want 503", w.Code)
	}

	if body := w.Body.String(); strings.Contains(body, "connection refused") || strings.Contains(body, "postgres") {
		t.Fatalf("response leaks cause: %s", body)
	}
}

// TestDependencyCheck_WrapsCause Причина сбоя не теряется: обёрнута с именем зависимости
func TestDependencyCheck_WrapsCause(t *testing.T) {
	err := Dependency{Name: "postgres", Probe: unavailable}.check(context.Background())

	if err == nil || !strings.Contains(err.Error(), "postgres unavailable: connection refused") {
		t.Fatalf("got %v", err)
	}
}
