package middleware

import (
	"context"
	"errors"
	"net/http"
	"strings"

	admindomain "example.com/parking-service/internal/domains/identity/admin"
	"example.com/parking-service/pkg/httpchain"
	"example.com/parking-service/pkg/httpresponse"
)

const bearerScheme = "bearer"

type adminContextKey struct{}

// authenticator Аутентификация администратора по токену
type authenticator interface {
	Authenticate(ctx context.Context, rawToken string) (*admindomain.Admin, error)
}

// JWTAuthMiddleware Bearer JWT → администратор в контексте; токен не принят — 401 без деталей проверки, сбой хранилища — 500
func JWTAuthMiddleware(service authenticator, response *httpresponse.Writer) httpchain.Middleware {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			token, ok := bearerToken(r.Header.Get("Authorization"))
			if !ok {
				response.Error(w, r, http.StatusUnauthorized, "требуется авторизация")

				return
			}

			admin, err := service.Authenticate(r.Context(), token)
			if errors.Is(err, admindomain.ErrInvalidToken) || errors.Is(err, admindomain.ErrUnauthorized) {
				response.Error(w, r, http.StatusUnauthorized, "токен недействителен")

				return
			}

			if err != nil {
				response.InternalError(w, r, err)

				return
			}

			next.ServeHTTP(w, r.WithContext(WithAdmin(r.Context(), admin)))
		})
	}
}

// WithAdmin Контекст с аутентифицированным администратором; пишет JWTAuthMiddleware, тесты — вместо неё
func WithAdmin(ctx context.Context, admin *admindomain.Admin) context.Context {
	return context.WithValue(ctx, adminContextKey{}, admin)
}

// AdminFromContext Аутентифицированный администратор; false — маршрут собран без JWTAuthMiddleware
func AdminFromContext(ctx context.Context) (*admindomain.Admin, bool) {
	admin, ok := ctx.Value(adminContextKey{}).(*admindomain.Admin)

	return admin, ok && admin != nil
}

// bearerToken Токен из заголовка Authorization; схема сравнивается без учёта регистра (RFC 7235)
func bearerToken(header string) (string, bool) {
	scheme, token, found := strings.Cut(header, " ")
	if !found || !strings.EqualFold(scheme, bearerScheme) {
		return "", false
	}

	token = strings.TrimSpace(token)

	return token, token != ""
}
