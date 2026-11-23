package httpmux

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

type fakeErrors struct{}

func (fakeErrors) Error(rw http.ResponseWriter, _ *http.Request, status int, message string) {
	rw.Header().Set("Content-Type", "application/json")
	rw.WriteHeader(status)

	if _, err := rw.Write([]byte(`{"error":{"message":"` + message + `"}}`)); err != nil {
		panic(err)
	}
}

func TestWrap_UnknownRouteAndMethodAreJSON(t *testing.T) {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /admin/v1/tariffs/{id}", func(w http.ResponseWriter, r *http.Request) {
		if _, err := w.Write([]byte(r.PathValue("id"))); err != nil {
			t.Error(err)
		}
	})

	handler := Wrap(mux, fakeErrors{})

	cases := map[string]struct {
		method, path string
		status       int
		allow, body  string
	}{
		"route":      {http.MethodGet, "/admin/v1/tariffs/7", http.StatusOK, "", "7"},
		"no route":   {http.MethodGet, "/nope", http.StatusNotFound, "", `"error"`},
		"bad method": {http.MethodDelete, "/admin/v1/tariffs/7", http.StatusMethodNotAllowed, "GET, HEAD", `"error"`},
	}

	for name, tc := range cases {
		recorder := httptest.NewRecorder()
		handler.ServeHTTP(recorder, httptest.NewRequest(tc.method, tc.path, http.NoBody))

		if recorder.Code != tc.status || recorder.Header().Get("Allow") != tc.allow || !strings.Contains(recorder.Body.String(), tc.body) {
			t.Errorf("%s: %d allow=%q body=%s", name, recorder.Code, recorder.Header().Get("Allow"), recorder.Body.String())
		}

		if tc.status != http.StatusOK && !strings.HasPrefix(recorder.Header().Get("Content-Type"), "application/json") {
			t.Errorf("%s: content type %q", name, recorder.Header().Get("Content-Type"))
		}
	}
}
