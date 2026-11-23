package pricelimits

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"example.com/parking-service/pkg/httpclient"
)

func newRepository(t *testing.T, status int, body string) *Repository {
	t.Helper()

	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/v1/partners/7/price-limit" {
			t.Errorf("path %s", r.URL.Path)
		}

		w.WriteHeader(status)

		if _, err := w.Write([]byte(body)); err != nil {
			t.Error(err)
		}
	}))
	t.Cleanup(server.Close)

	return NewRepository(httpclient.New(server.URL, time.Second))
}

func TestGetByPartnerID(t *testing.T) {
	limit, err := newRepository(t, http.StatusOK, `{"data":{"partner_id":7,"max_price":500}}`).GetByPartnerID(context.Background(), 7)
	if err != nil || limit.MaxPrice != 500 || limit.PartnerID != 7 {
		t.Fatalf("limit %+v, err %v", limit, err)
	}
}

func TestGetByPartnerIDNotFoundIsNoLimit(t *testing.T) {
	limit, err := newRepository(t, http.StatusNotFound, `not json`).GetByPartnerID(context.Background(), 7)
	if err != nil || limit != nil {
		t.Fatalf("limit %+v, err %v", limit, err)
	}
}

func TestGetByPartnerIDServerErrorHasPartnerID(t *testing.T) {
	_, err := newRepository(t, http.StatusBadGateway, ``).GetByPartnerID(context.Background(), 7)
	if err == nil || !strings.Contains(err.Error(), "partner_id=7") {
		t.Fatalf("got %v", err)
	}
}
