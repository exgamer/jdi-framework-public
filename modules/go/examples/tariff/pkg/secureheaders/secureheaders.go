// Package secureheaders Заголовки безопасности на каждом ответе
package secureheaders

import "net/http"

// Middleware nosniff: браузер не угадывает тип ответа по содержимому. Заголовка Server net/http не пишет
func Middleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Content-Type-Options", "nosniff")
		next.ServeHTTP(w, r)
	})
}
