// Package httpchain Цепочка middleware net/http
package httpchain

import "net/http"

// Middleware Обёртка обработчика net/http
type Middleware = func(http.Handler) http.Handler

// Wrap Первая middleware — внешняя: запрос проходит их в порядке аргументов, затем handler
func Wrap(handler http.Handler, middlewares ...Middleware) http.Handler {
	for i := len(middlewares) - 1; i >= 0; i-- {
		handler = middlewares[i](handler)
	}

	return handler
}
