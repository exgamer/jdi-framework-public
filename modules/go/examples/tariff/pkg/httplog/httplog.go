// Package httplog Лог запросов и перехват паники обработчика: паника — 500 JSON и отчёт в трекер, процесс продолжает работу
package httplog

import (
	"fmt"
	"log/slog"
	"net/http"
	"runtime/debug"
	"time"

	"example.com/parking-service/pkg/httpstatus"
)

// internalErrorWriter Ответ 500 формата API с отчётом причины в трекер
type internalErrorWriter interface {
	InternalError(rw http.ResponseWriter, r *http.Request, err error)
}

// Middleware Ставится после requestid.Middleware: ID запроса в записи дописывает логгер из ctx
func Middleware(logger *slog.Logger, response internalErrorWriter) func(http.Handler) http.Handler {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			started := time.Now()
			recorder := httpstatus.NewRecorder(w)

			defer func() {
				if recovered := recover(); recovered != nil {
					response.InternalError(recorder, r, fmt.Errorf("handler panic: %v\n%s", recovered, debug.Stack()))
				}

				logger.InfoContext(r.Context(), "http request",
					slog.String("method", r.Method), slog.String("path", r.URL.Path),
					slog.Int("status", recorder.Status), slog.Int64("duration_ms", time.Since(started).Milliseconds()))
			}()

			next.ServeHTTP(recorder, r)
		})
	}
}
