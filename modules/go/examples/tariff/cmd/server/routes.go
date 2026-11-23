package main

import (
	"bytes"
	"database/sql"
	"fmt"
	"log/slog"
	"net/http"
	"time"

	"example.com/parking-service/api"
	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	admindomain "example.com/parking-service/internal/domains/identity/admin"
	admintariff "example.com/parking-service/internal/entrypoints/admin/http/billing/tariff"
	adminmiddleware "example.com/parking-service/internal/entrypoints/admin/http/middleware"
	"example.com/parking-service/internal/entrypoints/system/http/healthcheck"
	"example.com/parking-service/internal/infrastructure/http/cityparking/pricelimits"
	jwtadmin "example.com/parking-service/internal/infrastructure/jwt/identity/admin"
	tariffpostgres "example.com/parking-service/internal/infrastructure/postgres/billing/tariff"
	adminpostgres "example.com/parking-service/internal/infrastructure/postgres/identity/admin"
	partnerpostgres "example.com/parking-service/internal/infrastructure/postgres/identity/partner"
	tariffworkflow "example.com/parking-service/internal/workflows/billing/tariff"
	"example.com/parking-service/pkg/buildinfo"
	"example.com/parking-service/pkg/errorreport"
	"example.com/parking-service/pkg/httpchain"
	"example.com/parking-service/pkg/httpclient"
	"example.com/parking-service/pkg/httplog"
	"example.com/parking-service/pkg/httpmetrics"
	"example.com/parking-service/pkg/httpmux"
	"example.com/parking-service/pkg/httpresponse"
	"example.com/parking-service/pkg/requestid"
	"example.com/parking-service/pkg/secureheaders"
)

// newRouter Сборка сервиса: репозитории → сервисы и workflow → обработчики → маршруты → общие middleware
func newRouter(cfg serverConfig, db *sql.DB, build buildinfo.Info, logger *slog.Logger) (http.Handler, error) {
	response := httpresponse.NewWriter(logger, errorreport.NewLogReporter(logger))
	metrics := httpmetrics.New()

	verifier, err := jwtadmin.NewVerifier(cfg.JWTPublicKey, cfg.JWTLeeway)
	if err != nil {
		return nil, fmt.Errorf("jwt verifier: %w", err)
	}

	adminService := admindomain.NewService(verifier, adminpostgres.NewRepository(db), admindomain.AuthSettings{GuardName: cfg.JWTGuardName})
	adminAuth := adminmiddleware.JWTAuthMiddleware(adminService, response)

	tariffRepository := tariffpostgres.NewRepository(db)
	priceLimits := pricelimits.NewRepository(httpclient.New(cfg.CityparkingBaseURL, cfg.CityparkingTimeout))

	tariffHandler := admintariff.NewHandler(
		tariffdomain.NewService(tariffRepository),
		tariffworkflow.NewCreateTariffWorkflow(tariffRepository, partnerpostgres.NewRepository(db), priceLimits),
		tariffdomain.NewSetDefaultTariffCommand(tariffRepository, tariffpostgres.NewTxManager(db)),
		tariffdomain.NewDeactivateTariffCommand(tariffRepository),
		response,
	)

	mux := http.NewServeMux()
	admintariff.SetRoutes(mux, tariffHandler, adminAuth, response)
	healthcheck.SetRoutes(mux, healthcheck.NewHandler(db, build, logger, response))
	mux.Handle("GET /metrics", metrics.Handler())

	if cfg.SwaggerEnabled {
		mux.HandleFunc("GET /swagger/doc.json", serveSwagger)
	}

	return httpchain.Wrap(
		httpmux.Wrap(mux, response),
		requestid.Middleware,
		secureheaders.Middleware,
		httplog.Middleware(logger, response),
		metrics.Middleware,
	), nil
}

// serveSwagger Схема OpenAPI; маршрут есть только при SWAGGER_ENABLED=true — на проде документация выключена
func serveSwagger(w http.ResponseWriter, r *http.Request) {
	http.ServeContent(w, r, "swagger.json", time.Time{}, bytes.NewReader(api.SwaggerJSON))
}
