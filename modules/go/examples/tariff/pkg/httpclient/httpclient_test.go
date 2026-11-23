package httpclient

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"example.com/parking-service/pkg/requestid"
)

func TestGetJSON_PassesRequestIDAndReportsStatus(t *testing.T) {
	var gotRequestID string

	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gotRequestID = r.Header.Get(requestid.HeaderName)

		if r.URL.Path == "/missing" {
			w.WriteHeader(http.StatusNotFound)

			return
		}

		if _, err := w.Write([]byte(`{"value": 7}`)); err != nil {
			t.Error(err)
		}
	}))
	defer server.Close()

	client := New(server.URL+"/", time.Second)
	ctx := requestid.WithRequestID(context.Background(), "req-1")

	var body struct {
		Value int `json:"value"`
	}
	if err := client.GetJSON(ctx, "/ok", &body); err != nil || body.Value != 7 {
		t.Fatalf("ok: %+v %v", body, err)
	}

	if gotRequestID != "req-1" {
		t.Fatalf("request id header: %q", gotRequestID)
	}

	if err := client.GetJSON(ctx, "/missing", &body); !IsStatus(err, http.StatusNotFound) || !errors.Is(err, ErrBadResponse) {
		t.Fatalf("missing: got %v, want status 404", err)
	}
}

func TestGetJSONBrokenBodyAndRefusedConnection(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		if _, err := w.Write([]byte("<html>")); err != nil {
			t.Error(err)
		}
	}))

	var body struct{}
	if err := New(server.URL, time.Second).GetJSON(context.Background(), "/", &body); !errors.Is(err, ErrBadResponse) {
		t.Fatalf("broken body: got %v, want ErrBadResponse", err)
	}

	server.Close()

	if err := New(server.URL, time.Second).GetJSON(context.Background(), "/", &body); !errors.Is(err, ErrUnavailable) {
		t.Fatalf("closed server: got %v, want ErrUnavailable", err)
	}
}

func TestGetJSONTimeout(t *testing.T) {
	release := make(chan struct{})

	server := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {
		<-release
	}))
	defer server.Close()
	defer close(release)

	var body struct{}
	if err := New(server.URL, 50*time.Millisecond).GetJSON(context.Background(), "/", &body); !errors.Is(err, ErrTimeout) {
		t.Fatalf("hung server: got %v, want ErrTimeout", err)
	}
}

func TestGetJSONRetriesTemporaryFailureOnly(t *testing.T) {
	cases := map[string]struct {
		statuses []int
		wantErr  bool
		calls    int
	}{
		"503 then ok":  {[]int{http.StatusServiceUnavailable, http.StatusOK}, false, 2},
		"502 thrice":   {[]int{http.StatusBadGateway, http.StatusBadGateway, http.StatusBadGateway}, true, maxAttempts},
		"400 no retry": {[]int{http.StatusBadRequest}, true, 1},
		"404 no retry": {[]int{http.StatusNotFound}, true, 1},
	}

	for name, tc := range cases {
		calls := 0

		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
			status := tc.statuses[min(calls, len(tc.statuses)-1)]
			calls++

			w.WriteHeader(status)

			if _, err := w.Write([]byte(`{}`)); err != nil {
				t.Error(err)
			}
		}))

		var body struct{}

		err := New(server.URL, time.Second).GetJSON(context.Background(), "/", &body)
		if (err != nil) != tc.wantErr || calls != tc.calls {
			t.Errorf("%s: err %v, calls %d, want %d", name, err, calls, tc.calls)
		}

		server.Close()
	}
}

func TestGetJSONNoRetryPastDeadline(t *testing.T) {
	calls := 0

	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		calls++
		w.WriteHeader(http.StatusServiceUnavailable)
	}))
	defer server.Close()

	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Millisecond)
	defer cancel()

	var body struct{}
	if err := New(server.URL, time.Second).GetJSON(ctx, "/", &body); err == nil || calls != 1 {
		t.Fatalf("err %v, calls %d: pause does not fit the deadline", err, calls)
	}
}

func TestOperationTimeoutCoversAllAttempts(t *testing.T) {
	c := New("http://example.test", time.Second)
	// три попытки по секунде и паузы 100+50 и 200+100 мс (база плюс предел джиттера)
	if want := 3*time.Second + 450*time.Millisecond; c.opTimeout != want {
		t.Fatalf("opTimeout = %s, want %s", c.opTimeout, want)
	}
}
