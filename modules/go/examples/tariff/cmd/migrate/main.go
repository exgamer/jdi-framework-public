// Миграции схемы БД: migrate up — применить новые, migrate down — откатить последнюю.
// Запуск — до выкатки кода (README, «Деплой»); сбой — в трекер ошибок и код выхода 1
package main

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"os"
	"os/signal"
	"syscall"
	"time"

	"example.com/parking-service/internal/migrations"
	"example.com/parking-service/pkg/config"
	"example.com/parking-service/pkg/errorreport"
	"example.com/parking-service/pkg/logger"
	"example.com/parking-service/pkg/sqldb"
)

const serviceName = "parking-service"

func main() {
	log, err := logger.New(os.Stdout, serviceName, os.Getenv("LOG_LEVEL"))
	if err == nil {
		err = run(log, os.Args[1:])
	}

	if err != nil {
		errorreport.NewLogReporter(log).Report(context.Background(), err, "migrate")
		os.Exit(1)
	}
}

func run(log *slog.Logger, args []string) error {
	if len(args) != 1 || (args[0] != "up" && args[0] != "down") {
		return errors.New("usage: migrate up|down")
	}

	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	env := config.New(os.Getenv)
	settings := sqldb.Settings{DSN: env.String("DATABASE_URL"), MaxOpenConns: 2, MaxIdleConns: 1, ConnMaxLifetime: time.Hour}

	if err := env.Err(); err != nil {
		return err
	}

	db, err := sqldb.Open(ctx, settings)
	if err != nil {
		return err
	}
	defer db.Close()

	if args[0] == "down" {
		version, err := migrations.Down(ctx, db)
		log.InfoContext(ctx, "migration rolled back", slog.String("version", version))

		return err
	}

	applied, err := migrations.Up(ctx, db)
	log.InfoContext(ctx, "migrations applied", slog.String("versions", fmt.Sprint(applied)))

	return err
}
