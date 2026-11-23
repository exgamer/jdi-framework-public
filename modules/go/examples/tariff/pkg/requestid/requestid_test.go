package requestid

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestMiddlewareKeepsValidAndReplacesUnsafeID(t *testing.T) {
	cases := map[string]struct {
		incoming string
		keep     bool
	}{
		"valid":     {"req-123_ABC", true},
		"missing":   {"", false},
		"injection": {"abc\r\nX-Admin: 1", false},
		"too long":  {string(make([]byte, maxLength+1)), false},
	}

	for name, tc := range cases {
		var got string

		handler := Middleware(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
			got, _ = FromContext(r.Context())
		}))

		request := httptest.NewRequest(http.MethodGet, "/", http.NoBody)
		request.Header.Set(HeaderName, tc.incoming)
		recorder := httptest.NewRecorder()
		handler.ServeHTTP(recorder, request)

		if got == "" || recorder.Header().Get(HeaderName) != got {
			t.Errorf("%s: context %q, response header %q", name, got, recorder.Header().Get(HeaderName))
		}

		if tc.keep != (got == tc.incoming) {
			t.Errorf("%s: incoming %q, got %q", name, tc.incoming, got)
		}
	}
}

func TestFromContextOutsideRequest(t *testing.T) {
	if _, ok := FromContext(context.Background()); ok {
		t.Fatal("no request id outside HTTP request")
	}
}
