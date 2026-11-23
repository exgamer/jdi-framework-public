package main

import (
	"crypto/rand"
	"crypto/rsa"
	"crypto/x509"
	"database/sql"
	"encoding/base64"
	"encoding/json"
	"encoding/pem"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"example.com/parking-service/api"
	"example.com/parking-service/pkg/buildinfo"
)

func newTestRouter(t *testing.T) http.Handler {
	t.Helper()

	key, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		t.Fatal(err)
	}

	publicDER, err := x509.MarshalPKIXPublicKey(&key.PublicKey)
	if err != nil {
		t.Fatal(err)
	}

	publicPEM := pem.EncodeToMemory(&pem.Block{Type: "PUBLIC KEY", Bytes: publicDER})

	// Пул без подключения: sql.Open соединяется лениво, маршрутам БД здесь не нужна
	db, err := sql.Open("pgx", "postgres://127.0.0.1:1/none?connect_timeout=1")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { db.Close() })

	cfg := serverConfig{
		JWTPublicKey:       base64.StdEncoding.EncodeToString(publicPEM),
		JWTGuardName:       "admin-api",
		CityparkingBaseURL: "http://127.0.0.1:1",
		CityparkingTimeout: time.Second,
		SwaggerEnabled:     true,
	}

	router, err := newRouter(cfg, db, buildinfo.Info{Version: "test"}, slog.New(slog.NewTextHandler(io.Discard, nil)))
	if err != nil {
		t.Fatal(err)
	}

	return router
}

// TestDocumentedRoutesAreRegistered Каждый маршрут из api/swagger.json зарегистрирован: не 404 маршрутизатора и не 405
func TestDocumentedRoutesAreRegistered(t *testing.T) {
	var spec struct {
		Paths map[string]map[string]json.RawMessage `json:"paths"`
	}
	if err := json.Unmarshal(api.SwaggerJSON, &spec); err != nil {
		t.Fatal(err)
	}

	router := newTestRouter(t)

	for path, methods := range spec.Paths {
		for method := range methods {
			target := strings.ReplaceAll(path, "{id}", "1")
			recorder := httptest.NewRecorder()
			router.ServeHTTP(recorder, httptest.NewRequest(strings.ToUpper(method), target, http.NoBody))

			if recorder.Code == http.StatusMethodNotAllowed || strings.Contains(recorder.Body.String(), "маршрут не найден") {
				t.Errorf("%s %s documented but not routed: %d", method, path, recorder.Code)
			}
		}
	}
}

func TestUnknownRouteAndMethodAreJSON(t *testing.T) {
	router := newTestRouter(t)

	cases := map[string]struct {
		method, path string
		status       int
	}{
		"no route":   {http.MethodGet, "/nope", http.StatusNotFound},
		"bad method": {http.MethodDelete, "/admin/v1/tariffs/1", http.StatusMethodNotAllowed},
		"swagger":    {http.MethodGet, "/swagger/doc.json", http.StatusOK},
		"metrics":    {http.MethodGet, "/metrics", http.StatusOK},
	}

	for name, tc := range cases {
		recorder := httptest.NewRecorder()
		router.ServeHTTP(recorder, httptest.NewRequest(tc.method, tc.path, http.NoBody))

		if recorder.Code != tc.status {
			t.Errorf("%s: %d, want %d", name, recorder.Code, tc.status)
		}

		if recorder.Header().Get("X-Content-Type-Options") != "nosniff" || recorder.Header().Get("X-Request-ID") == "" {
			t.Errorf("%s: headers %v", name, recorder.Header())
		}

		if tc.status >= 400 && !strings.HasPrefix(recorder.Header().Get("Content-Type"), "application/json") {
			t.Errorf("%s: content type %q", name, recorder.Header().Get("Content-Type"))
		}
	}
}
