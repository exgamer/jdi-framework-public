package healthcheck

import "net/http"

// SetRoutes Пробы оркестратора: вне схемы /{context}/v1/… и без аутентификации — снаружи закрыты на ingress
func SetRoutes(mux *http.ServeMux, handler *Handler) {
	mux.HandleFunc("GET /health/live", handler.Live)
	mux.HandleFunc("GET /health/ready", handler.Ready)
}
