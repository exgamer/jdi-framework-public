package requestbody

import (
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestReadLimited(t *testing.T) {
	cases := map[string]struct {
		body    io.Reader
		want    string
		wantErr error
		noBody  bool
	}{
		"no body":        {http.NoBody, "", nil, true},
		"empty body":     {strings.NewReader(""), "", nil, true},
		"exactly limit":  {strings.NewReader("12345"), "12345", nil, false},
		"limit plus one": {strings.NewReader("123456"), "", ErrTooLarge, false},
	}

	for name, tc := range cases {
		request := httptest.NewRequest(http.MethodPost, "/", tc.body)

		body, err := ReadLimited(httptest.NewRecorder(), request, 5)
		if !errors.Is(err, tc.wantErr) || string(body) != tc.want {
			t.Errorf("%s: body %q err %v", name, body, err)
		}

		if tc.noBody && request.Body != http.NoBody {
			t.Errorf("%s: Body must stay http.NoBody", name)
		}
	}
}

func TestReadLimitedReturnsBodyToRequest(t *testing.T) {
	request := httptest.NewRequest(http.MethodPost, "/", strings.NewReader(`{"a":1}`))

	if _, err := ReadLimited(httptest.NewRecorder(), request, DefaultLimit); err != nil {
		t.Fatal(err)
	}

	again, err := io.ReadAll(request.Body)
	if err != nil || string(again) != `{"a":1}` {
		t.Fatalf("body after read: %q, %v", again, err)
	}
}

func TestDecodeObject(t *testing.T) {
	type payload struct {
		ID int64 `json:"id"`
	}

	cases := map[string]struct {
		body      string
		malformed bool
		typeErr   bool
	}{
		"object":          {`{"id": 1}`, false, false},
		"trailing space":  {"{\"id\": 1}\n", false, false},
		"array":           {`[{"id": 1}]`, true, false},
		"two objects":     {`{"id": 1}{"id": 2}`, true, false},
		"broken":          {`{"id": `, true, false},
		"empty":           {``, true, false},
		"bigint overflow": {`{"id": 9223372036854775808}`, false, true},
		"string id":       {`{"id": "1"}`, false, true},
	}

	for name, tc := range cases {
		err := DecodeObject([]byte(tc.body), &payload{})

		var typeErr *json.UnmarshalTypeError
		if errors.Is(err, ErrMalformed) != tc.malformed || errors.As(err, &typeErr) != tc.typeErr {
			t.Errorf("%s: got %v", name, err)
		}
	}
}
