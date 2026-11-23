// Package httpresponse Ответы JSON одного формата для всех обработчиков и middleware:
// запись — {"data": …}, список — {"data": […], "meta": {…}}, ошибка — {"error": {"code", "message", "fields"}}
package httpresponse

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"net/http"

	"example.com/parking-service/pkg/apperror"
	"example.com/parking-service/pkg/httpclient"
	"example.com/parking-service/pkg/requestbody"
)

// ListMeta Пагинация списка
type ListMeta struct {
	Page    int   `json:"page"`
	PerPage int   `json:"per_page"`
	Total   int64 `json:"total"`
}

type dataBody struct {
	Data any `json:"data"`
}

type listBody struct {
	Data any      `json:"data"`
	Meta ListMeta `json:"meta"`
}

type errorBody struct {
	Error errorData `json:"error"`
}

type errorData struct {
	Code    string `json:"code"`
	Message string `json:"message"`
	// Fields Поле запроса → сообщение; только у 422
	Fields map[string]string `json:"fields,omitempty"`
}

// reporter Трекер ошибок
type reporter interface {
	Report(ctx context.Context, err error, component string)
}

func NewWriter(logger *slog.Logger, reporter reporter) *Writer {
	return &Writer{logger: logger, reporter: reporter}
}

// Writer Пишет ответ; что клиенту не показывается — причина 500 в трекер, сбой записи ответа в лог
type Writer struct {
	logger   *slog.Logger
	reporter reporter
}

func (w *Writer) Data(rw http.ResponseWriter, r *http.Request, status int, data any) {
	w.write(rw, r, status, dataBody{Data: data})
}

// List items — пустой слайс, не nil: клиент получает [], а не null
func (w *Writer) List(rw http.ResponseWriter, r *http.Request, items any, meta ListMeta) {
	w.write(rw, r, http.StatusOK, listBody{Data: items, Meta: meta})
}

// Error Ошибка клиента с кодом по статусу; message — текст для клиента
func (w *Writer) Error(rw http.ResponseWriter, r *http.Request, status int, message string) {
	w.write(rw, r, status, errorBody{Error: errorData{Code: codeFor(status), Message: message}})
}

// ValidationError 422 с сообщениями по полям
func (w *Writer) ValidationError(rw http.ResponseWriter, r *http.Request, fields map[string]string) {
	body := errorBody{Error: errorData{
		Code:    codeFor(http.StatusUnprocessableEntity),
		Message: "данные не прошли проверку",
		Fields:  fields,
	}}

	w.write(rw, r, http.StatusUnprocessableEntity, body)
}

// InternalError 500 без деталей; причина — в трекер ошибок
func (w *Writer) InternalError(rw http.ResponseWriter, r *http.Request, err error) {
	w.reporter.Report(r.Context(), err, "http")
	w.Error(rw, r, http.StatusInternalServerError, "внутренняя ошибка сервера")
}

// Failure Ошибка сценария: apperror — по виду (404, 422); сбой внешнего сервиса — 502/503/504 с причиной в трекер;
// прочее — 500 с причиной в трекер
func (w *Writer) Failure(rw http.ResponseWriter, r *http.Request, err error) {
	if status, ok := upstreamStatus(err); ok {
		w.reporter.Report(r.Context(), err, "upstream")
		w.Error(rw, r, status, "внешний сервис не ответил, повторите запрос позже")

		return
	}

	var appErr *apperror.Error
	if !errors.As(err, &appErr) {
		w.InternalError(rw, r, err)

		return
	}

	switch appErr.Kind {
	case apperror.KindNotFound:
		w.Error(rw, r, http.StatusNotFound, appErr.Message)
	case apperror.KindValidation:
		w.ValidationError(rw, r, appErr.Fields)
	case apperror.KindUnprocessable:
		w.Error(rw, r, http.StatusUnprocessableEntity, appErr.Message)
	default:
		w.InternalError(rw, r, err)
	}
}

// BodyError Ошибка чтения тела: больше предела — 413, не один JSON-объект — 400, тип поля не тот — 422 по полю
func (w *Writer) BodyError(rw http.ResponseWriter, r *http.Request, err error) {
	var typeErr *json.UnmarshalTypeError

	switch {
	case errors.Is(err, requestbody.ErrTooLarge):
		w.Error(rw, r, http.StatusRequestEntityTooLarge, "тело запроса больше 1 МБ")
	case errors.Is(err, requestbody.ErrMalformed):
		w.Error(rw, r, http.StatusBadRequest, "тело запроса — один JSON-объект")
	case errors.As(err, &typeErr):
		w.ValidationError(rw, r, map[string]string{typeErr.Field: "неверный тип или значение вне диапазона"})
	default:
		w.InternalError(rw, r, err)
	}
}

func upstreamStatus(err error) (int, bool) {
	switch {
	case errors.Is(err, httpclient.ErrBadResponse):
		return http.StatusBadGateway, true
	case errors.Is(err, httpclient.ErrUnavailable):
		return http.StatusServiceUnavailable, true
	case errors.Is(err, httpclient.ErrTimeout):
		return http.StatusGatewayTimeout, true
	default:
		return 0, false
	}
}

func (w *Writer) write(rw http.ResponseWriter, r *http.Request, status int, body any) {
	payload, err := json.Marshal(body)
	if err != nil {
		w.reporter.Report(r.Context(), fmt.Errorf("encode response failed: %w", err), "http")
		payload = []byte(`{"error":{"code":"internal_error","message":"внутренняя ошибка сервера"}}`)
		status = http.StatusInternalServerError
	}

	rw.Header().Set("Content-Type", "application/json; charset=utf-8")
	rw.WriteHeader(status)

	// Клиент закрыл соединение — ответ уже не доставить, остаётся след в логе
	if _, err := rw.Write(payload); err != nil {
		w.logger.WarnContext(r.Context(), "write response failed", slog.String("error", err.Error()))
	}
}
