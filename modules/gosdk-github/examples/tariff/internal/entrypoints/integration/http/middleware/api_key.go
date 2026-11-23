package middleware

import (
	"errors"
	"net/http"

	"github.com/exgamer/gosdk-http-core/pkg/response"
	"github.com/gin-gonic/gin"

	partnerdomain "example.com/parking-service/internal/domains/identity/partner"
)

// APIKeyMiddleware Пропускает запрос с ключом партнёра из конфига; ключ не передан или не совпал — 401 без Sentry
func APIKeyMiddleware(service *partnerdomain.Service) gin.HandlerFunc {
	return func(c *gin.Context) {
		if err := service.AuthenticateAPIKey(c.GetHeader(APIKeyHeaderName)); err != nil {
			response.ErrorResponseUntrackableSentry(c, http.StatusUnauthorized, errors.New("требуется ключ API"), nil)

			return
		}

		c.Next()
	}
}
