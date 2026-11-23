package middleware

import (
	"context"
	"errors"
	"net/http"
	"strings"

	"github.com/exgamer/gosdk-http-core/pkg/constants"
	"github.com/exgamer/gosdk-http-core/pkg/response"
	"github.com/gin-gonic/gin"

	admindomain "example.com/parking-service/internal/domains/identity/admin"
)

type adminContextKey struct{}

// JWTAuthMiddleware Bearer JWT сервиса авторизации → администратор в контексте; токен не принят — 401 без деталей и Sentry, сбой хранилища — 500
func JWTAuthMiddleware(service *admindomain.Service) gin.HandlerFunc {
	return func(c *gin.Context) {
		token, ok := bearerToken(c.GetHeader(constants.AuthorizationHeaderName))
		if !ok {
			response.ErrorResponseUntrackableSentry(c, http.StatusUnauthorized, errors.New("требуется авторизация"), nil)

			return
		}

		admin, err := service.Authenticate(c.Request.Context(), token)
		if errors.Is(err, admindomain.ErrInvalidToken) || errors.Is(err, admindomain.ErrUnauthorized) {
			response.ErrorResponseUntrackableSentry(c, http.StatusUnauthorized, errors.New("токен недействителен"), nil)

			return
		}

		if err != nil {
			response.ErrorResponse(c, err)

			return
		}

		c.Request = c.Request.WithContext(WithAdmin(c.Request.Context(), admin))

		c.Next()
	}
}

// WithAdmin Контекст с аутентифицированным администратором; пишет JWTAuthMiddleware, тесты точки входа — вместо неё
func WithAdmin(ctx context.Context, admin *admindomain.Admin) context.Context {
	return context.WithValue(ctx, adminContextKey{}, admin)
}

// AdminFromContext Аутентифицированный администратор; нет значения в контексте — ошибка: маршрут собран без JWTAuthMiddleware
func AdminFromContext(ctx context.Context) (*admindomain.Admin, error) {
	admin, ok := ctx.Value(adminContextKey{}).(*admindomain.Admin)
	if !ok || admin == nil {
		return nil, errors.New("admin: not in context, JWTAuthMiddleware is missing on the route")
	}

	return admin, nil
}

// bearerToken Токен из заголовка Authorization; схема сравнивается без учёта регистра (RFC 7235)
func bearerToken(header string) (string, bool) {
	scheme, token, found := strings.Cut(header, " ")
	if !found || !strings.EqualFold(scheme, bearerScheme) {
		return "", false
	}

	token = strings.TrimSpace(token)
	if token == "" {
		return "", false
	}

	return token, true
}
