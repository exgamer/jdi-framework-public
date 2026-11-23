// Package httpmux ServeMux с ответами 404 и 405 в формате API: маршрута нет — 404 JSON, метод не тот — 405 JSON с Allow
package httpmux

import "net/http"

// errorWriter Ответ-ошибка формата API
type errorWriter interface {
	Error(rw http.ResponseWriter, r *http.Request, status int, message string)
}

// headerRecorder Запоминает заголовки и код ответа mux, тело (текст) отбрасывает
type headerRecorder struct {
	header http.Header
	status int
}

func (h *headerRecorder) Header() http.Header {
	return h.header
}

func (h *headerRecorder) Write(body []byte) (int, error) {
	return len(body), nil
}

func (h *headerRecorder) WriteHeader(status int) {
	h.status = status
}

// Wrap Найденный маршрут обслуживает mux; не найденный — ответ mux (404, 405 с Allow, редирект) переводится в JSON
func Wrap(mux *http.ServeMux, response errorWriter) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if _, pattern := mux.Handler(r); pattern != "" {
			mux.ServeHTTP(w, r)

			return
		}

		recorder := &headerRecorder{header: http.Header{}, status: http.StatusOK}
		mux.ServeHTTP(recorder, r)

		switch recorder.status {
		case http.StatusMethodNotAllowed:
			w.Header().Set("Allow", recorder.header.Get("Allow"))
			response.Error(w, r, http.StatusMethodNotAllowed, "метод не поддерживается")
		case http.StatusNotFound:
			response.Error(w, r, http.StatusNotFound, "маршрут не найден")
		default:
			for key, values := range recorder.header {
				w.Header()[key] = values
			}

			w.WriteHeader(recorder.status)
		}
	})
}
