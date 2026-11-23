// Package errorreport Отправка в трекер ошибки, которую намеренно не пробрасывают (паника, 500, сбой консольной команды).
// Конкретный трекер подключает проект; здесь — запись в лог с меткой error_report для сбора из логов
package errorreport

import (
	"context"
	"log/slog"
)

func NewLogReporter(logger *slog.Logger) *LogReporter {
	return &LogReporter{logger: logger}
}

type LogReporter struct {
	logger *slog.Logger
}

// Report component — где поймана ошибка (http, migrate)
func (r *LogReporter) Report(ctx context.Context, err error, component string) {
	r.logger.ErrorContext(ctx, "error reported",
		slog.Bool("error_report", true), slog.String("component", component), slog.String("error", err.Error()))
}
