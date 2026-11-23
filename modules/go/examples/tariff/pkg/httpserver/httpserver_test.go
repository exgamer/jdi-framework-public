package httpserver

import (
	"context"
	"io"
	"log/slog"
	"net/http"
	"testing"
	"time"
)

func TestRunStopsOnContextCancel(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	logger := slog.New(slog.NewTextHandler(io.Discard, nil))
	done := make(chan error, 1)

	go func() {
		done <- Run(ctx, logger, "127.0.0.1:0", http.NotFoundHandler())
	}()

	cancel()

	select {
	case err := <-done:
		if err != nil {
			t.Fatal(err)
		}
	case <-time.After(5 * time.Second):
		t.Fatal("server did not stop")
	}
}

func TestRunReportsListenFailure(t *testing.T) {
	logger := slog.New(slog.NewTextHandler(io.Discard, nil))

	if err := Run(context.Background(), logger, "bad-address", http.NotFoundHandler()); err == nil {
		t.Fatal("listen failure must be returned")
	}
}
