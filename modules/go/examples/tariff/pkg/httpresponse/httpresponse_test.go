package httpresponse

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"example.com/parking-service/pkg/apperror"
	"example.com/parking-service/pkg/httpclient"
	"example.com/parking-service/pkg/requestbody"
)

type fakeReporter struct {
	errs []error
}

func (f *fakeReporter) Report(_ context.Context, err error, _ string) {
	f.errs = append(f.errs, err)
}

func TestFormats_DataListAndError(t *testing.T) {
	var logs bytes.Buffer

	writer := NewWriter(slog.New(slog.NewTextHandler(&logs, nil)), &fakeReporter{})
	request := httptest.NewRequest(http.MethodGet, "/", http.NoBody)

	cases := map[string]struct {
		write func(http.ResponseWriter)
		want  string
	}{
		"data": {func(rw http.ResponseWriter) { writer.Data(rw, request, http.StatusCreated, map[string]int{"id": 1}) }, `{"data":{"id":1}}`},
		"list": {func(rw http.ResponseWriter) { writer.List(rw, request, []int{}, ListMeta{Page: 1, PerPage: 20}) }, `{"data":[],"meta":{"page":1,"per_page":20,"total":0}}`},
		"error": {func(rw http.ResponseWriter) {
			writer.Error(rw, request, http.StatusNotFound, "тариф не найден")
		}, `{"error":{"code":"not_found","message":"тариф не найден"}}`},
		"fields": {func(rw http.ResponseWriter) { writer.ValidationError(rw, request, map[string]string{"id": "x"}) }, `{"error":{"code":"validation_failed","message":"данные не прошли проверку","fields":{"id":"x"}}}`},
	}

	for name, tc := range cases {
		recorder := httptest.NewRecorder()
		tc.write(recorder)

		if got := recorder.Body.String(); got != tc.want {
			t.Errorf("%s: %s, want %s", name, got, tc.want)
		}
	}
}

func TestInternalErrorHidesCause(t *testing.T) {
	reporter := &fakeReporter{}
	writer := NewWriter(slog.New(slog.NewTextHandler(io.Discard, nil)), reporter)
	recorder := httptest.NewRecorder()

	writer.InternalError(recorder, httptest.NewRequest(http.MethodGet, "/", http.NoBody), errors.New("dial tcp 10.0.0.5:5432"))

	if recorder.Code != http.StatusInternalServerError || strings.Contains(recorder.Body.String(), "10.0.0.5") {
		t.Fatalf("response leaks cause: %d %s", recorder.Code, recorder.Body.String())
	}

	if len(reporter.errs) != 1 || !strings.Contains(reporter.errs[0].Error(), "10.0.0.5") {
		t.Fatal("cause not reported")
	}
}

func TestFailureAndBodyErrorStatuses(t *testing.T) {
	writer := NewWriter(slog.New(slog.NewTextHandler(io.Discard, nil)), &fakeReporter{})
	request := httptest.NewRequest(http.MethodGet, "/", http.NoBody)

	typeErr := requestbody.DecodeObject([]byte(`{"id": "x"}`), &struct {
		ID int64 `json:"id"`
	}{})

	cases := map[string]struct {
		write func(http.ResponseWriter)
		want  int
	}{
		"not found": {func(rw http.ResponseWriter) { writer.Failure(rw, request, apperror.NotFound("нет")) }, http.StatusNotFound},
		"validation": {func(rw http.ResponseWriter) {
			writer.Failure(rw, request, apperror.Validation(map[string]string{"a": "b"}))
		}, http.StatusUnprocessableEntity},
		"unprocessable": {func(rw http.ResponseWriter) { writer.Failure(rw, request, apperror.Unprocessable("нельзя")) }, http.StatusUnprocessableEntity},
		"upstream bad": {func(rw http.ResponseWriter) {
			writer.Failure(rw, request, fmt.Errorf("x: %w", httpclient.ErrBadResponse))
		}, http.StatusBadGateway},
		"upstream down": {func(rw http.ResponseWriter) { writer.Failure(rw, request, httpclient.ErrUnavailable) }, http.StatusServiceUnavailable},
		"upstream slow": {func(rw http.ResponseWriter) { writer.Failure(rw, request, httpclient.ErrTimeout) }, http.StatusGatewayTimeout},
		"technical":     {func(rw http.ResponseWriter) { writer.Failure(rw, request, errors.New("db down")) }, http.StatusInternalServerError},
		"too large":     {func(rw http.ResponseWriter) { writer.BodyError(rw, request, requestbody.ErrTooLarge) }, http.StatusRequestEntityTooLarge},
		"malformed":     {func(rw http.ResponseWriter) { writer.BodyError(rw, request, requestbody.ErrMalformed) }, http.StatusBadRequest},
		"field type":    {func(rw http.ResponseWriter) { writer.BodyError(rw, request, typeErr) }, http.StatusUnprocessableEntity},
	}

	for name, tc := range cases {
		recorder := httptest.NewRecorder()
		tc.write(recorder)

		if recorder.Code != tc.want {
			t.Errorf("%s: %d, want %d", name, recorder.Code, tc.want)
		}
	}
}
