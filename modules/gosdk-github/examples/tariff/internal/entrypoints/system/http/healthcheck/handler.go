package healthcheck

import (
	"errors"
	"net/http"

	"github.com/exgamer/gosdk-core/pkg/logger"
	"github.com/exgamer/gosdk-http-core/pkg/response"
	"github.com/gin-gonic/gin"
)

// errNotReady Ответ пробы без причины: адреса и тексты драйверов наружу не отдаются
var errNotReady = errors.New("сервис не готов принимать трафик")

// NewHandler version — версия сборки (APP_VERSION) в ответе обеих проб
func NewHandler(version string, dependencies ...Dependency) *Handler {
	return &Handler{version: version, dependencies: dependencies}
}

// Handler Пробы liveness и readiness; readiness проверяет Postgres, Redis и RabbitMQ, причина отказа — только в лог
//
// Author: First Last <name@example.com>
type Handler struct {
	version      string
	dependencies []Dependency
}

// @Summary		Liveness probe
// @Description	Процесс запущен; зависимости не проверяются
// @Tags			system-healthcheck
// @Produce		json
// @Success		200	{object}	statusResponse
// @Router			/healthcheck/liveness [get]
func (h *Handler) Live() gin.HandlerFunc {
	return func(c *gin.Context) {
		response.Success(c, statusData{Status: statusOK, Version: h.version})
	}
}

// @Summary		Readiness probe
// @Description	Сервис готов принимать трафик: Postgres, Redis и RabbitMQ доступны
// @Tags			system-healthcheck
// @Produce		json
// @Success		200	{object}	statusResponse
// @Failure		503	{object}	structures.InternalServerResponse
// @Router			/healthcheck/readiness [get]
func (h *Handler) Ready() gin.HandlerFunc {
	return func(c *gin.Context) {
		for _, dependency := range h.dependencies {
			if err := dependency.check(c.Request.Context()); err != nil {
				// Проба повторяется каждые несколько секунд — причина в лог без errorreporter, иначе Sentry засыпает однотипными событиями
				logger.Warning(c.Request.Context(), "readiness: "+err.Error())
				response.ErrorResponseUntrackableSentry(c, http.StatusServiceUnavailable, errNotReady, nil)

				return
			}
		}

		response.Success(c, statusData{Status: statusOK, Version: h.version})
	}
}
