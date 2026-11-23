// Package httpserver HTTP-сервер с таймаутами и плавной остановкой по отмене контекста
package httpserver

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"time"
)

const (
	readHeaderTimeout = 5 * time.Second
	readTimeout       = 15 * time.Second
	writeTimeout      = 30 * time.Second
	idleTimeout       = 60 * time.Second
	// shutdownTimeout Сколько ждать запросы в работе после сигнала остановки
	shutdownTimeout = 20 * time.Second
)

// Run Слушает addr до отмены ctx (сигнал остановки), затем дожидается запросов в работе; сбой запуска — ошибка
func Run(ctx context.Context, logger *slog.Logger, addr string, handler http.Handler) error {
	server := &http.Server{
		Addr:              addr,
		Handler:           handler,
		ReadHeaderTimeout: readHeaderTimeout,
		ReadTimeout:       readTimeout,
		WriteTimeout:      writeTimeout,
		IdleTimeout:       idleTimeout,
		ErrorLog:          slog.NewLogLogger(logger.Handler(), slog.LevelError),
	}

	served := make(chan error, 1)

	go func() {
		served <- server.ListenAndServe()
	}()

	logger.InfoContext(ctx, "http server started", slog.String("addr", addr))

	select {
	case err := <-served:
		return fmt.Errorf("http server failed (addr=%s): %w", addr, err)
	case <-ctx.Done():
	}

	shutdownCtx, cancel := context.WithTimeout(context.WithoutCancel(ctx), shutdownTimeout)
	defer cancel()

	if err := server.Shutdown(shutdownCtx); err != nil {
		return fmt.Errorf("http server shutdown failed: %w", err)
	}

	if err := <-served; !errors.Is(err, http.ErrServerClosed) {
		return fmt.Errorf("http server failed (addr=%s): %w", addr, err)
	}

	logger.InfoContext(ctx, "http server stopped")

	return nil
}
