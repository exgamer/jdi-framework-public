package healthcheck

import (
	"context"
	"log/slog"
	"net/http"
	"time"

	"example.com/parking-service/pkg/buildinfo"
	"example.com/parking-service/pkg/httpresponse"
)

// probeTimeout Проба не ждёт дольше: оркестратор вызывает её раз в несколько секунд
const probeTimeout = 2 * time.Second

// pinger Обязательная зависимость, без которой сервис не обслуживает запросы
type pinger interface {
	PingContext(ctx context.Context) error
}

// statusData Состояние и версия сборки: при инциденте видно, что задеплоено
type statusData struct {
	Status  string `json:"status"`
	Version string `json:"version"`
	Commit  string `json:"commit"`
}

func NewHandler(database pinger, build buildinfo.Info, logger *slog.Logger, response *httpresponse.Writer) *Handler {
	return &Handler{database: database, build: build, logger: logger, response: response}
}

// Handler Пробы liveness и readiness; readiness проверяет обязательные зависимости (БД)
//
// Author: First Last <name@example.com>
type Handler struct {
	database pinger
	build    buildinfo.Info
	logger   *slog.Logger
	response *httpresponse.Writer
}

// Live Процесс жив и отвечает
//
//	@Summary	Liveness
//	@Tags		system
//	@Produce	json
//	@Success	200	{object}	liveResponse
//	@Router		/health/live [get]
func (h *Handler) Live(w http.ResponseWriter, r *http.Request) {
	h.response.Data(w, r, http.StatusOK, h.status())
}

// Ready БД отвечает; нет — 503 без причины в ответе, причина — предупреждением в лог: проба частая, трекеру — шум
//
//	@Summary	Readiness
//	@Tags		system
//	@Produce	json
//	@Success	200	{object}	liveResponse
//	@Failure	503	{object}	errorResponse
//	@Router		/health/ready [get]
func (h *Handler) Ready(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), probeTimeout)
	defer cancel()

	if err := h.database.PingContext(ctx); err != nil {
		h.logger.WarnContext(ctx, "readiness probe failed", slog.String("dependency", "postgres"), slog.String("error", err.Error()))
		h.response.Error(w, r, http.StatusServiceUnavailable, "сервис не готов")

		return
	}

	h.response.Data(w, r, http.StatusOK, h.status())
}

func (h *Handler) status() statusData {
	return statusData{Status: "ok", Version: h.build.Version, Commit: h.build.Commit}
}

// liveResponse Только для документации API
type liveResponse struct {
	Data statusData `json:"data"`
}

// errorResponse Только для документации API
type errorResponse struct {
	Error struct {
		Code    string `json:"code"`
		Message string `json:"message"`
	} `json:"error"`
}
