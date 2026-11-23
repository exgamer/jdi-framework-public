package vatrate

import (
	"github.com/exgamer/gosdk-core/pkg/app"
	"github.com/exgamer/gosdk-http-core/pkg/middleware"
	"github.com/gin-gonic/gin"

	adminmiddleware "example.com/parking-service/internal/entrypoints/admin/http/middleware"
)

// SetRoutes Админка ставок НДС: JWT администратора, право на каждый маршрут, проверка тела на маршруте с телом.
// Скоупа владельца нет: ставки — справочник без владельца
func SetRoutes(a *app.App, router *gin.Engine, handler *Handler, adminAuth gin.HandlerFunc) {
	service := router.Group("/api")
	{
		service.Use(middleware.RequestInfoMiddleware(a))
		service.Use(middleware.LoggerMiddleware())
		service.Use(middleware.DebugMiddleware())
		service.Use(middleware.SentryMiddleware())

		billing := service.Group("/admin/v1/billing")
		{
			billing.Use(middleware.FormattedResponseMiddleware())
			billing.Use(middleware.MetricsMiddleware(a))
			billing.Use(adminAuth)

			billing.GET("/vat-rates/:id", adminmiddleware.RequirePermissionMiddleware("parking.admin.vat-rates.view"), handler.View())
			billing.POST("/vat-rates", adminmiddleware.RequirePermissionMiddleware("parking.admin.vat-rates.create"), adminmiddleware.RequireJSONBodyMiddleware(), handler.Create())
		}
	}
}
