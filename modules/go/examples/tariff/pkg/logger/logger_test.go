package logger

import (
	"bytes"
	"context"
	"encoding/json"
	"testing"

	"example.com/parking-service/pkg/requestid"
)

func TestNewWritesServiceAndRequestID(t *testing.T) {
	var out bytes.Buffer

	log, err := New(&out, "parking-service", "debug")
	if err != nil {
		t.Fatal(err)
	}

	log.InfoContext(requestid.WithRequestID(context.Background(), "req-1"), "hello")

	var record map[string]any
	if err := json.Unmarshal(out.Bytes(), &record); err != nil {
		t.Fatal(err)
	}

	for key, want := range map[string]string{"service": "parking-service", "request_id": "req-1", "msg": "hello", "level": "INFO"} {
		if record[key] != want {
			t.Errorf("%s = %v, want %s", key, record[key], want)
		}
	}

	if _, ok := record["time"]; !ok {
		t.Error("no time")
	}
}

func TestNewUnknownLevel(t *testing.T) {
	log, err := New(&bytes.Buffer{}, "parking-service", "loud")
	if err == nil || log == nil {
		t.Fatalf("logger %v, err %v", log, err)
	}
}
