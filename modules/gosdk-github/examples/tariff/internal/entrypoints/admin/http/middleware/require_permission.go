package middleware

import (
	"errors"
	"fmt"
	"net/http"
	"slices"

	"github.com/exgamer/gosdk-http-core/pkg/response"
	"github.com/gin-gonic/gin"

	admindomain "example.com/parking-service/internal/domains/identity/admin"
)

// RequirePermissionMiddleware Пропускает администратора с правом permission, super-admin — без проверки; нет права — 403
func RequirePermissionMiddleware(permission string) gin.HandlerFunc {
	return func(c *gin.Context) {
		admin, err := AdminFromContext(c.Request.Context())
		// Ставится после JWTAuthMiddleware: без администратора в контексте — 500, маршрут собран неверно
		if err != nil {
			response.ErrorResponse(c, fmt.Errorf("require permission: %w", err))

			return
		}

		isSuperAdmin := slices.Contains(admin.SystemRoles, admindomain.SuperAdminRole)
		if !isSuperAdmin && !slices.Contains(admin.Permissions, permission) {
			response.ErrorResponseUntrackableSentry(c, http.StatusForbidden, errors.New("недостаточно прав"), nil)

			return
		}

		c.Next()
	}
}
