package middleware

import (
	"context"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	admindomain "example.com/parking-service/internal/domains/identity/admin"
	"example.com/parking-service/pkg/httpresponse"
	"example.com/parking-service/pkg/requestbody"
)

type fakeAuthenticator struct {
	admin *admindomain.Admin
	err   error
}

type noReporter struct{}

func (noReporter) Report(context.Context, error, string) {}

func (f fakeAuthenticator) Authenticate(context.Context, string) (*admindomain.Admin, error) {
	return f.admin, f.err
}

func newResponse() *httpresponse.Writer {
	return httpresponse.NewWriter(slog.New(slog.NewTextHandler(io.Discard, nil)), noReporter{})
}

func serve(handler http.Handler, request *http.Request) int {
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, request)

	return recorder.Code
}

func okHandler() http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusNoContent)
	})
}

func withAdmin(request *http.Request, admin *admindomain.Admin) *http.Request {
	return request.WithContext(WithAdmin(request.Context(), admin))
}

func TestJWTAuthMiddleware_AdminInContextOnlyForValidBearer(t *testing.T) {
	cases := map[string]struct {
		header        string
		authenticator fakeAuthenticator
		want          int
	}{
		"lowercase scheme": {"bearer token", fakeAuthenticator{admin: &admindomain.Admin{ID: 1}}, http.StatusNoContent},
		"no header":        {"", fakeAuthenticator{}, http.StatusUnauthorized},
		"basic scheme":     {"Basic token", fakeAuthenticator{}, http.StatusUnauthorized},
		"revoked":          {"Bearer token", fakeAuthenticator{err: admindomain.ErrUnauthorized}, http.StatusUnauthorized},
		"storage down":     {"Bearer token", fakeAuthenticator{err: errors.New("db down")}, http.StatusInternalServerError},
	}

	for name, tc := range cases {
		request := httptest.NewRequest(http.MethodGet, "/", http.NoBody)
		request.Header.Set("Authorization", tc.header)

		if got := serve(JWTAuthMiddleware(tc.authenticator, newResponse())(okHandler()), request); got != tc.want {
			t.Errorf("%s: %d, want %d", name, got, tc.want)
		}
	}
}

func TestRequirePermissionWithoutAdminIs500(t *testing.T) {
	request := httptest.NewRequest(http.MethodGet, "/", http.NoBody)

	if got := serve(RequirePermissionMiddleware("x", newResponse())(okHandler()), request); got != http.StatusInternalServerError {
		t.Fatalf("status %d", got)
	}
}

func TestResolveAdminPartnersPutsScopeAndKeepsNoBody(t *testing.T) {
	var scope tariffdomain.PartnerScope

	var body io.ReadCloser

	handler := ResolveAdminPartnersMiddleware(newResponse())(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		scope, _ = PartnerScopeFromContext(r.Context())
		body = r.Body
	}))

	request := withAdmin(httptest.NewRequest(http.MethodGet, "/", http.NoBody), &admindomain.Admin{AllowedPartnerIDs: []int64{10}})
	serve(handler, request)

	if scope.All || !scope.Allows(10) || scope.Allows(20) {
		t.Fatalf("scope %+v", scope)
	}

	if body != http.NoBody {
		t.Fatal("GET without body must reach handler with http.NoBody")
	}
}

func TestResolveAdminPartnersAdminWithoutPartnersSeesNothing(t *testing.T) {
	var scope tariffdomain.PartnerScope

	handler := ResolveAdminPartnersMiddleware(newResponse())(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		scope, _ = PartnerScopeFromContext(r.Context())
	}))

	serve(handler, withAdmin(httptest.NewRequest(http.MethodGet, "/", http.NoBody), &admindomain.Admin{}))

	if !scope.IsEmpty() {
		t.Fatalf("scope %+v, want empty", scope)
	}
}

func TestResolveAdminPartnersRejects(t *testing.T) {
	admin := &admindomain.Admin{AllowedPartnerIDs: []int64{10}}
	tooLarge := `{"name":"` + strings.Repeat("a", requestbody.DefaultLimit) + `"}`

	cases := map[string]struct {
		target, contentType, body string
		want                      int
	}{
		"foreign in query":  {"/?partner_id=20", "", "", http.StatusForbidden},
		"foreign in body":   {"/", "application/json", `{"partner_id":20}`, http.StatusForbidden},
		"own in body":       {"/", "application/json", `{"partner_id":10}`, http.StatusNoContent},
		"repeated any case": {"/", "application/json", `{"partner_id":10,"Partner_Id":20}`, http.StatusBadRequest},
		"trailing object":   {"/", "application/json", `{"partner_id":10} {}`, http.StatusBadRequest},
		"not json body":     {"/", "text/plain", `partner_id=20`, http.StatusUnsupportedMediaType},
		"body over 1 MB":    {"/", "application/json", tooLarge, http.StatusRequestEntityTooLarge},
	}

	for name, tc := range cases {
		request := httptest.NewRequest(http.MethodPost, tc.target, strings.NewReader(tc.body))
		request.Header.Set("Content-Type", tc.contentType)

		if got := serve(ResolveAdminPartnersMiddleware(newResponse())(okHandler()), withAdmin(request, admin)); got != tc.want {
			t.Errorf("%s: %d, want %d", name, got, tc.want)
		}
	}
}

func TestResolveAdminPartnersWithoutAdminIs500(t *testing.T) {
	request := httptest.NewRequest(http.MethodGet, "/", http.NoBody)

	if got := serve(ResolveAdminPartnersMiddleware(newResponse())(okHandler()), request); got != http.StatusInternalServerError {
		t.Fatalf("status %d", got)
	}
}

func TestRequireJSON(t *testing.T) {
	for contentType, want := range map[string]int{
		"application/json; charset=utf-8": http.StatusNoContent,
		"multipart/form-data":             http.StatusUnsupportedMediaType,
		"":                                http.StatusUnsupportedMediaType,
	} {
		request := httptest.NewRequest(http.MethodPost, "/", strings.NewReader("{}"))
		request.Header.Set("Content-Type", contentType)

		if got := serve(RequireJSONMiddleware(newResponse())(okHandler()), request); got != want {
			t.Errorf("%q: %d, want %d", contentType, got, want)
		}
	}
}
