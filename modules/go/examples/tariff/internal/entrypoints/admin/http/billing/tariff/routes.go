package tariff

import (
	"net/http"

	adminmiddleware "example.com/parking-service/internal/entrypoints/admin/http/middleware"
	"example.com/parking-service/pkg/httpchain"
	"example.com/parking-service/pkg/httpresponse"
)

const (
	permissionView   = "parking.admin.tariffs.view"
	permissionCreate = "parking.admin.tariffs.create"
	permissionUpdate = "parking.admin.tariffs.update"
)

// SetRoutes Админка тарифов: JWT администратора и скоуп его партнёров на всех маршрутах, право — на каждом,
// только JSON — на маршрутах с телом
func SetRoutes(mux *http.ServeMux, handler *Handler, adminAuth httpchain.Middleware, response *httpresponse.Writer) {
	partners := adminmiddleware.ResolveAdminPartnersMiddleware(response)
	requireJSON := adminmiddleware.RequireJSONMiddleware(response)
	view := adminmiddleware.RequirePermissionMiddleware(permissionView, response)
	create := adminmiddleware.RequirePermissionMiddleware(permissionCreate, response)
	update := adminmiddleware.RequirePermissionMiddleware(permissionUpdate, response)

	mux.Handle("GET /admin/v1/tariffs", httpchain.Wrap(http.HandlerFunc(handler.Index), adminAuth, view, partners))
	mux.Handle("GET /admin/v1/tariffs/{id}", httpchain.Wrap(http.HandlerFunc(handler.View), adminAuth, view, partners))
	mux.Handle("POST /admin/v1/tariffs", httpchain.Wrap(http.HandlerFunc(handler.Create), adminAuth, create, requireJSON, partners))
	mux.Handle("PATCH /admin/v1/tariffs/{id}", httpchain.Wrap(http.HandlerFunc(handler.Update), adminAuth, update, requireJSON, partners))
	mux.Handle("POST /admin/v1/tariffs/{id}/set-default", httpchain.Wrap(http.HandlerFunc(handler.SetDefault), adminAuth, update, partners))
	mux.Handle("POST /admin/v1/tariffs/{id}/deactivate", httpchain.Wrap(http.HandlerFunc(handler.Deactivate), adminAuth, update, partners))
}
