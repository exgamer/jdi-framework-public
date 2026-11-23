// Package logger JSON-лог в stdout: уровень, время, сервис, сообщение, контекст; ID запроса из ctx — в каждой записи
package logger

import (
	"context"
	"fmt"
	"io"
	"log/slog"
	"strings"

	"example.com/parking-service/pkg/requestid"
)

// New Логгер сервиса; неизвестный уровень — логгер уровня info и ошибка: вызывающий решает, стартовать ли
func New(w io.Writer, service, level string) (*slog.Logger, error) {
	var parsed slog.Level

	var err error

	if level != "" {
		if unmarshalErr := parsed.UnmarshalText([]byte(strings.ToUpper(level))); unmarshalErr != nil {
			parsed = slog.LevelInfo
			err = fmt.Errorf("LOG_LEVEL %q: %w", level, unmarshalErr)
		}
	}

	handler := slog.NewJSONHandler(w, &slog.HandlerOptions{Level: parsed})

	return slog.New(contextHandler{Handler: handler}).With(slog.String("service", service)), err
}

// contextHandler Дописывает ID запроса из ctx: вызывающему не нужно передавать его в каждую запись
type contextHandler struct {
	slog.Handler
}

func (h contextHandler) Handle(ctx context.Context, record slog.Record) error {
	if id, ok := requestid.FromContext(ctx); ok {
		record.AddAttrs(slog.String("request_id", id))
	}

	return h.Handler.Handle(ctx, record)
}

func (h contextHandler) WithAttrs(attrs []slog.Attr) slog.Handler {
	return contextHandler{Handler: h.Handler.WithAttrs(attrs)}
}

func (h contextHandler) WithGroup(name string) slog.Handler {
	return contextHandler{Handler: h.Handler.WithGroup(name)}
}
