package middleware

import (
	"errors"
	"net/http"

	"github.com/exgamer/gosdk-http-core/pkg/response"
	"github.com/gin-gonic/gin"
)

// RequireJSONBodyMiddleware Тело маршрута с телом — только application/json, иначе 415. Предел тела (больше 10 МиБ — 413), один
// JSON-объект и форма без тегов form (415) — ValidateRequestBody хендлера (http-core ≥ v1.11.0); XML, YAML, TOML, msgpack и protobuf
// он по-прежнему биндит по Content-Type — мимо JSON-контракта, поэтому Content-Type проверяется здесь. Тело не читает.
// Скоуп владельца не ставит: маршрут с {owner}_id — ещё и ResolveAdminParkingsMiddleware на группе
func RequireJSONBodyMiddleware() gin.HandlerFunc {
	return func(c *gin.Context) {
		if c.ContentType() != gin.MIMEJSON {
			response.ErrorResponseUntrackableSentry(c, http.StatusUnsupportedMediaType, errors.New("тело запроса — только application/json"), nil)

			return
		}

		c.Next()
	}
}
