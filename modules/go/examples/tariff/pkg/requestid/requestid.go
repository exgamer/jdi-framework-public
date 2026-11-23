// Package requestid ID запроса: принимается из заголовка или создаётся, кладётся в контекст и уходит дальше во внешние вызовы
package requestid

import (
	"context"
	"crypto/rand"
	"net/http"
)

// HeaderName Заголовок ID запроса во входящих и исходящих HTTP-запросах
const HeaderName = "X-Request-ID"

// maxLength Чужой ID длиннее — заменяется своим: значение попадает в логи
const maxLength = 64

type contextKey struct{}

// Middleware Берёт ID из заголовка или создаёт новый, кладёт в контекст и в заголовок ответа
func Middleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		id := r.Header.Get(HeaderName)
		if !isValid(id) {
			id = rand.Text()
		}

		w.Header().Set(HeaderName, id)
		next.ServeHTTP(w, r.WithContext(WithRequestID(r.Context(), id)))
	})
}

// WithRequestID Контекст с ID запроса
func WithRequestID(ctx context.Context, id string) context.Context {
	return context.WithValue(ctx, contextKey{}, id)
}

// FromContext ID текущего запроса; false — вызов не из HTTP-запроса
func FromContext(ctx context.Context) (string, bool) {
	id, ok := ctx.Value(contextKey{}).(string)

	return id, ok && id != ""
}

// isValid Буквы, цифры, дефис и подчёркивание: значение пишется в логи и в заголовки исходящих запросов
func isValid(id string) bool {
	if id == "" || len(id) > maxLength {
		return false
	}

	for _, char := range id {
		isLetter := (char >= 'a' && char <= 'z') || (char >= 'A' && char <= 'Z')
		isDigit := char >= '0' && char <= '9'

		if !isLetter && !isDigit && char != '-' && char != '_' {
			return false
		}
	}

	return true
}
