package middleware

import (
	"errors"
	"net/http"

	"example.com/parking-service/pkg/httpchain"
	"example.com/parking-service/pkg/httpresponse"
)

// RequirePermissionMiddleware Пропускает администратора с правом permission, super-admin — без проверки; нет права — 403.
// Ставится после JWTAuthMiddleware: без администратора в контексте — 500, маршрут собран неверно
func RequirePermissionMiddleware(permission string, response *httpresponse.Writer) httpchain.Middleware {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			admin, ok := AdminFromContext(r.Context())
			if !ok {
				response.InternalError(w, r, errors.New("require permission: no admin in context, JWTAuthMiddleware is missing on the route"))

				return
			}

			if !admin.HasPermission(permission) {
				response.Error(w, r, http.StatusForbidden, "недостаточно прав")

				return
			}

			next.ServeHTTP(w, r)
		})
	}
}
