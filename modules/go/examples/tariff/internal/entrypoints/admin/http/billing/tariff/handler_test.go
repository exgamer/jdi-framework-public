package tariff

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	admindomain "example.com/parking-service/internal/domains/identity/admin"
	adminmiddleware "example.com/parking-service/internal/entrypoints/admin/http/middleware"
	tariffworkflow "example.com/parking-service/internal/workflows/billing/tariff"
	"example.com/parking-service/pkg/httpclient"
	"example.com/parking-service/pkg/httpresponse"
)

const (
	ownPartner     = 10
	foreignPartner = 20
)

// fakeAuthenticator Токен — ключ администратора
type fakeAuthenticator map[string]*admindomain.Admin

type noReporter struct{}

func (noReporter) Report(context.Context, error, string) {}

func (f fakeAuthenticator) Authenticate(_ context.Context, token string) (*admindomain.Admin, error) {
	admin, ok := f[token]
	if !ok {
		return nil, admindomain.ErrInvalidToken
	}

	return admin, nil
}

// fakeTariffs Тарифы по ID в памяти, скоуп — как в репозитории
type fakeTariffs struct {
	items  map[int64]*tariffdomain.Tariff
	search *tariffdomain.Search
}

func (f *fakeTariffs) GetByID(_ context.Context, id int64, scope tariffdomain.PartnerScope) (*tariffdomain.Tariff, error) {
	tariff, ok := f.items[id]
	if !ok || !scope.Allows(tariff.PartnerID) {
		return nil, tariffdomain.ErrTariffNotFound
	}

	return tariff, nil
}

func (f *fakeTariffs) Paginated(_ context.Context, search *tariffdomain.Search) (*tariffdomain.Paginated, error) {
	f.search = search

	return &tariffdomain.Paginated{Items: []*tariffdomain.Tariff{f.items[1]}, Total: 1}, nil
}

func (f *fakeTariffs) Update(ctx context.Context, id int64, scope tariffdomain.PartnerScope, patch *tariffdomain.Patch) (*tariffdomain.Tariff, error) {
	tariff, err := f.GetByID(ctx, id, scope)
	if err != nil {
		return nil, err
	}

	updated := *tariff
	if patch.Name != nil {
		updated.Name = *patch.Name
	}

	return &updated, nil
}

type fakeCreate struct {
	params *tariffworkflow.CreateTariffParams
	err    error
}

func (f *fakeCreate) Exec(_ context.Context, params *tariffworkflow.CreateTariffParams) (*tariffdomain.Tariff, error) {
	f.params = params
	if f.err != nil {
		return nil, f.err
	}

	return tariffdomain.NewTariff(tariffdomain.Tariff{ID: 5, PartnerID: params.PartnerID, Name: params.Name}), nil
}

type fakeTransition struct {
	tariffs *fakeTariffs
	err     error
}

func (f *fakeTransition) Exec(ctx context.Context, id int64, scope tariffdomain.PartnerScope) (*tariffdomain.Tariff, error) {
	if f.err != nil {
		return nil, f.err
	}

	return f.tariffs.GetByID(ctx, id, scope)
}

type fixture struct {
	mux        *http.ServeMux
	tariffs    *fakeTariffs
	create     *fakeCreate
	deactivate *fakeTransition
}

func newFixture() *fixture {
	response := httpresponse.NewWriter(slog.New(slog.NewTextHandler(io.Discard, nil)), noReporter{})
	tariffs := &fakeTariffs{items: map[int64]*tariffdomain.Tariff{
		1: tariffdomain.NewTariff(tariffdomain.Tariff{ID: 1, PartnerID: ownPartner, Name: "Стандарт"}),
		2: tariffdomain.NewTariff(tariffdomain.Tariff{ID: 2, PartnerID: foreignPartner, Name: "Чужой"}),
	}}
	create := &fakeCreate{}
	deactivate := &fakeTransition{tariffs: tariffs}
	authenticator := fakeAuthenticator{
		"admin":  {ID: 1, Permissions: []string{permissionView, permissionCreate, permissionUpdate}, AllowedPartnerIDs: []int64{ownPartner}},
		"viewer": {ID: 2, Permissions: []string{permissionView}, AllowedPartnerIDs: []int64{ownPartner}},
		"root":   {ID: 3, SystemRoles: []string{admindomain.SuperAdminRole}},
	}

	mux := http.NewServeMux()
	handler := NewHandler(tariffs, create, &fakeTransition{tariffs: tariffs}, deactivate, response)
	SetRoutes(mux, handler, adminmiddleware.JWTAuthMiddleware(authenticator, response), response)

	return &fixture{mux: mux, tariffs: tariffs, create: create, deactivate: deactivate}
}

func (f *fixture) do(t *testing.T, method, target, token, body string) *httptest.ResponseRecorder {
	t.Helper()

	request := httptest.NewRequest(method, target, strings.NewReader(body))
	if body == "" {
		request = httptest.NewRequest(method, target, http.NoBody)
	}

	if body != "" {
		request.Header.Set("Content-Type", "application/json")
	}

	if token != "" {
		request.Header.Set("Authorization", "Bearer "+token)
	}

	recorder := httptest.NewRecorder()
	f.mux.ServeHTTP(recorder, request)

	return recorder
}

func TestRoutesStatuses(t *testing.T) {
	cases := []struct {
		name, method, target, token, body string
		want                              int
	}{
		{"no token", http.MethodGet, "/admin/v1/tariffs/1", "", "", http.StatusUnauthorized},
		{"bad token", http.MethodGet, "/admin/v1/tariffs/1", "stolen", "", http.StatusUnauthorized},
		{"own tariff", http.MethodGet, "/admin/v1/tariffs/1", "admin", "", http.StatusOK},
		{"foreign tariff is 404", http.MethodGet, "/admin/v1/tariffs/2", "admin", "", http.StatusNotFound},
		{"super-admin sees foreign", http.MethodGet, "/admin/v1/tariffs/2", "root", "", http.StatusOK},
		{"id 0", http.MethodGet, "/admin/v1/tariffs/0", "admin", "", http.StatusUnprocessableEntity},
		{"id negative", http.MethodGet, "/admin/v1/tariffs/-1", "admin", "", http.StatusUnprocessableEntity},
		{"id not a number", http.MethodGet, "/admin/v1/tariffs/abc", "admin", "", http.StatusUnprocessableEntity},
		{"id above bigint", http.MethodPost, "/admin/v1/tariffs/9223372036854775808/deactivate", "admin", "", http.StatusUnprocessableEntity},
		{"list foreign partner_id", http.MethodGet, "/admin/v1/tariffs?partner_id=20", "admin", "", http.StatusForbidden},
		{"list page too deep", http.MethodGet, "/admin/v1/tariffs?page=10001", "admin", "", http.StatusUnprocessableEntity},
		{"viewer cannot create", http.MethodPost, "/admin/v1/tariffs", "viewer", `{"partner_id":10}`, http.StatusForbidden},
		{"create foreign partner", http.MethodPost, "/admin/v1/tariffs", "admin", `{"partner_id":20,"name":"Н","currency":"KZT","price":1}`, http.StatusForbidden},
		{"create invalid format", http.MethodPost, "/admin/v1/tariffs", "admin", `{"partner_id":10,"currency":"EUR"}`, http.StatusUnprocessableEntity},
		{"create two objects", http.MethodPost, "/admin/v1/tariffs", "admin", `{"partner_id":10}{"partner_id":20}`, http.StatusBadRequest},
		{"create repeated partner_id", http.MethodPost, "/admin/v1/tariffs", "admin", `{"partner_id":10,"PARTNER_ID":20}`, http.StatusBadRequest},
		{"create wrong type", http.MethodPost, "/admin/v1/tariffs", "admin", `{"partner_id":10,"price":"1"}`, http.StatusUnprocessableEntity},
		{"update foreign is 404", http.MethodPatch, "/admin/v1/tariffs/2", "admin", `{"name":"Новый"}`, http.StatusNotFound},
		{"update own", http.MethodPatch, "/admin/v1/tariffs/1", "admin", `{"name":"Новый"}`, http.StatusOK},
		{"deactivate own", http.MethodPost, "/admin/v1/tariffs/1/deactivate", "admin", "", http.StatusOK},
	}

	for _, tc := range cases {
		f := newFixture()

		if got := f.do(t, tc.method, tc.target, tc.token, tc.body); got.Code != tc.want {
			t.Errorf("%s: %d, want %d (%s)", tc.name, got.Code, tc.want, got.Body.String())
		}
	}
}

func TestCreatePassesParamsAndReturns201(t *testing.T) {
	f := newFixture()

	got := f.do(t, http.MethodPost, "/admin/v1/tariffs", "admin", `{"partner_id":10,"name":"Ночной","currency":"KZT","grace_minutes":15,"price":500}`)
	if got.Code != http.StatusCreated {
		t.Fatalf("status %d: %s", got.Code, got.Body.String())
	}

	if f.create.params.PartnerID != ownPartner || f.create.params.Price != 500 || f.create.params.GraceMinutes != 15 {
		t.Fatalf("params %+v", f.create.params)
	}
}

// TestCreateUpstreamFailure Сбой реестра лимитов — 502/503/504 по типу ошибки клиента, не 500
func TestCreateUpstreamFailure(t *testing.T) {
	cases := map[error]int{
		fmt.Errorf("price limit: %w", httpclient.ErrBadResponse): http.StatusBadGateway,
		fmt.Errorf("price limit: %w", httpclient.ErrUnavailable): http.StatusServiceUnavailable,
		fmt.Errorf("price limit: %w", httpclient.ErrTimeout):     http.StatusGatewayTimeout,
		errors.New("db down"): http.StatusInternalServerError,
	}

	for err, want := range cases {
		f := newFixture()
		f.create.err = err

		got := f.do(t, http.MethodPost, "/admin/v1/tariffs", "admin", `{"partner_id":10,"name":"Ночной","currency":"KZT","price":500}`)
		if got.Code != want || !strings.HasPrefix(got.Header().Get("Content-Type"), "application/json") {
			t.Errorf("%v: %d %s", err, got.Code, got.Header().Get("Content-Type"))
		}
	}
}

func TestCreateWithFormBodyIs415(t *testing.T) {
	f := newFixture()
	request := httptest.NewRequest(http.MethodPost, "/admin/v1/tariffs", strings.NewReader("partner_id=20"))
	request.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	request.Header.Set("Authorization", "Bearer admin")
	recorder := httptest.NewRecorder()

	f.mux.ServeHTTP(recorder, request)

	if recorder.Code != http.StatusUnsupportedMediaType {
		t.Fatalf("status %d", recorder.Code)
	}
}

func TestIndexFirstPageAndScope(t *testing.T) {
	f := newFixture()

	got := f.do(t, http.MethodGet, "/admin/v1/tariffs?page=0", "admin", "")
	if got.Code != http.StatusOK {
		t.Fatalf("status %d: %s", got.Code, got.Body.String())
	}

	if f.tariffs.search.Page != 1 || f.tariffs.search.PerPage != defaultPerPage || f.tariffs.search.Scope.All {
		t.Fatalf("search %+v", f.tariffs.search)
	}

	var body struct {
		Data []tariffData          `json:"data"`
		Meta httpresponse.ListMeta `json:"meta"`
	}
	if err := json.Unmarshal(got.Body.Bytes(), &body); err != nil {
		t.Fatal(err)
	}

	if len(body.Data) != 1 || body.Meta.Total != 1 || body.Meta.Page != 1 {
		t.Fatalf("body %+v", body)
	}
}

func TestDeactivateInactiveIs422(t *testing.T) {
	f := newFixture()
	f.deactivate.err = tariffdomain.ErrTariffInactive

	if got := f.do(t, http.MethodPost, "/admin/v1/tariffs/1/deactivate", "admin", ""); got.Code != http.StatusUnprocessableEntity {
		t.Fatalf("status %d", got.Code)
	}
}

func TestRouteWithoutScopeMiddlewareIs500(t *testing.T) {
	response := httpresponse.NewWriter(slog.New(slog.NewTextHandler(io.Discard, nil)), noReporter{})
	handler := NewHandler(&fakeTariffs{}, &fakeCreate{}, &fakeTransition{}, &fakeTransition{}, response)
	request := httptest.NewRequest(http.MethodGet, "/admin/v1/tariffs/1", http.NoBody)
	request.SetPathValue("id", "1")
	recorder := httptest.NewRecorder()

	handler.View(recorder, request)

	if recorder.Code != http.StatusInternalServerError {
		t.Fatalf("status %d, scope must not default to unrestricted", recorder.Code)
	}
}
