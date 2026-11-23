package vatrate

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	gosdkmiddleware "github.com/exgamer/gosdk-http-core/pkg/middleware"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/assert"

	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
	adminmiddleware "example.com/parking-service/internal/entrypoints/admin/http/middleware"
	"example.com/parking-service/internal/testsupport/billingfakes"
)

func newRouter(vatRates *billingfakes.VatRateRepository) *gin.Engine {
	gin.SetMode(gin.TestMode)

	handler := NewHandler(vatratedomain.NewService(vatRates))

	r := gin.New()
	r.Use(gosdkmiddleware.FormattedResponseMiddleware())
	r.GET("/vat-rates/:id", handler.View())
	r.POST("/vat-rates", adminmiddleware.RequireJSONBodyMiddleware(), handler.Create())

	return r
}

// TestHandler_View_FoundOrNotFound Есть ставка — 200, нет — 404, id пути не положительное целое — 422 с полем id до сервиса
func TestHandler_View_FoundOrNotFound(t *testing.T) {
	cases := []struct {
		target string
		want   int
		field  string
	}{
		{"/vat-rates/1", http.StatusOK, `"percent":12`},
		{"/vat-rates/2", http.StatusNotFound, ""},
		{"/vat-rates/abc", http.StatusUnprocessableEntity, `"id"`},
		{"/vat-rates/0", http.StatusUnprocessableEntity, `"id"`},
		{"/vat-rates/-1", http.StatusUnprocessableEntity, `"id"`},
	}

	for _, tc := range cases {
		t.Run(tc.target, func(t *testing.T) {
			r := newRouter(billingfakes.NewVatRateRepository(&vatratedomain.VatRate{ID: 1, Name: "НДС", Percent: 12}))

			w := httptest.NewRecorder()
			r.ServeHTTP(w, httptest.NewRequest(http.MethodGet, tc.target, nil))

			assert.Equal(t, tc.want, w.Code, w.Body.String())
			assert.Contains(t, w.Body.String(), tc.field)
		})
	}
}

// TestHandler_Create_ValidatesInput Нулевая ставка — 201; percent не передан или больше 100, пустое название — 422; не JSON — 415
func TestHandler_Create_ValidatesInput(t *testing.T) {
	cases := []struct {
		name        string
		contentType string
		body        string
		want        int
		field       string
	}{
		{"valid", gin.MIMEJSON, `{"name":"НДС","percent":12}`, http.StatusCreated, `"percent":12`},
		{"zero rate", gin.MIMEJSON, `{"name":"Нулевая","percent":0}`, http.StatusCreated, `"percent":0`},
		{"without percent", gin.MIMEJSON, `{"name":"НДС"}`, http.StatusUnprocessableEntity, `"percent"`},
		{"percent over 100", gin.MIMEJSON, `{"name":"НДС","percent":101}`, http.StatusUnprocessableEntity, `"percent"`},
		{"blank name", gin.MIMEJSON, `{"name":"  ","percent":12}`, http.StatusUnprocessableEntity, `"name"`},
		{"not json", "application/x-www-form-urlencoded", `name=НДС&percent=12`, http.StatusUnsupportedMediaType, ""},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			vatRates := billingfakes.NewVatRateRepository()
			r := newRouter(vatRates)

			req := httptest.NewRequest(http.MethodPost, "/vat-rates", strings.NewReader(tc.body))
			req.Header.Set("Content-Type", tc.contentType)

			w := httptest.NewRecorder()
			r.ServeHTTP(w, req)

			assert.Equal(t, tc.want, w.Code, w.Body.String())
			assert.Contains(t, w.Body.String(), tc.field)

			if tc.want != http.StatusCreated {
				assert.Empty(t, vatRates.Items, "ставка не создана")
			}
		})
	}
}
