package httprequest

import (
	"net/http"
	"net/http/httptest"
	"net/url"
	"testing"
)

func TestPathID_OnlyPositiveBigint(t *testing.T) {
	cases := map[string]bool{
		"1":                   true,
		"9223372036854775807": true,
		"9223372036854775808": false,
		"0":                   false,
		"-1":                  false,
		"abc":                 false,
	}

	for raw, want := range cases {
		request := httptest.NewRequest(http.MethodGet, "/", http.NoBody)
		request.SetPathValue("id", raw)

		if _, ok := PathID(request, "id"); ok != want {
			t.Errorf("%q: ok=%v, want %v", raw, ok, want)
		}
	}
}

func TestQueryID_MissingIsZeroAndZeroIsRejected(t *testing.T) {
	if id, ok := QueryID(url.Values{}, "partner_id"); !ok || id != 0 {
		t.Fatalf("missing: %d %v", id, ok)
	}

	if _, ok := QueryID(url.Values{"partner_id": {"0"}}, "partner_id"); ok {
		t.Fatal("0 must be rejected")
	}
}

func TestPagination_DefaultsAndBounds(t *testing.T) {
	cases := map[string]struct {
		query   string
		want    Page
		invalid []string
	}{
		"defaults":        {"", Page{Page: 1, PerPage: 20}, nil},
		"page 0 is first": {"page=0&per_page=0", Page{Page: 1, PerPage: 20}, nil},
		"explicit":        {"page=3&per_page=100", Page{Page: 3, PerPage: 100}, nil},
		"negative page":   {"page=-1", Page{Page: 1, PerPage: 20}, []string{"page"}},
		"too deep":        {"page=10001&per_page=101", Page{Page: 1, PerPage: 20}, []string{"page", "per_page"}},
		"not a number":    {"page=x", Page{Page: 1, PerPage: 20}, []string{"page"}},
	}

	for name, tc := range cases {
		values, err := url.ParseQuery(tc.query)
		if err != nil {
			t.Fatal(err)
		}

		page, fields := Pagination(values, 20)
		if page != tc.want || len(fields) != len(tc.invalid) {
			t.Errorf("%s: page %+v fields %v", name, page, fields)
		}

		for _, field := range tc.invalid {
			if _, ok := fields[field]; !ok {
				t.Errorf("%s: field %q not reported", name, field)
			}
		}
	}
}
