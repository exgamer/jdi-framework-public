package tariff

import (
	"github.com/exgamer/gosdk-core/pkg/app"
	"github.com/exgamer/gosdk-http-core/pkg/middleware"
	"github.com/gin-gonic/gin"
)

// SetRoutes Машинный вызов партнёра: сначала ключ API, затем подпись
func SetRoutes(a *app.App, router *gin.Engine, handler *Handler, auth AuthMiddlewares) {
	service := router.Group("/api")
	{
		// LoggerMiddleware нет: на DEBUG он пишет заголовки и не маскирует Api-Key
		service.Use(middleware.RequestInfoMiddleware(a))
		service.Use(middleware.DebugMiddleware())
		service.Use(middleware.SentryMiddleware())

		billing := service.Group("/integration/v1/billing")
		{
			billing.Use(middleware.FormattedResponseMiddleware())
			billing.Use(middleware.MetricsMiddleware(a))
			billing.Use(auth.APIKey)
			billing.Use(auth.Signature)

			billing.GET("/tariffs/:id", handler.View())
		}
	}
}
