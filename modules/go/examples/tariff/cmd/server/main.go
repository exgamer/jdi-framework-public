// Сервис тарифов: админка тарифов партнёров по HTTP.
//
//	@title						parking-service
//	@version					1.0
//	@description				Тарифы партнёров: админка
//	@BasePath					/
//	@securityDefinitions.apikey	BearerAuth
//	@in							header
//	@name						Authorization
//	@description				Bearer JWT сервиса авторизации
package main

import (
	"context"
	"log/slog"
	"os"
	"os/signal"
	"syscall"

	"example.com/parking-service/pkg/buildinfo"
	"example.com/parking-service/pkg/httpserver"
	"example.com/parking-service/pkg/logger"
	"example.com/parking-service/pkg/sqldb"
)

// serviceName ID сервиса в каждой записи лога
const serviceName = "parking-service"

func main() {
	log, err := logger.New(os.Stdout, serviceName, os.Getenv("LOG_LEVEL"))
	if err == nil {
		err = run(log)
	}

	if err != nil {
		log.Error("server stopped with error", slog.String("error", err.Error()))
		os.Exit(1)
	}
}

func run(log *slog.Logger) error {
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	cfg, err := loadConfig(os.Getenv)
	if err != nil {
		return err
	}

	db, err := sqldb.Open(ctx, cfg.Database)
	if err != nil {
		return err
	}
	defer db.Close()

	build := buildinfo.Read()
	log.InfoContext(ctx, "server starting", slog.String("version", build.Version), slog.String("commit", build.Commit))

	router, err := newRouter(cfg, db, build, log)
	if err != nil {
		return err
	}

	return httpserver.Run(ctx, log, cfg.HTTPAddr, router)
}
