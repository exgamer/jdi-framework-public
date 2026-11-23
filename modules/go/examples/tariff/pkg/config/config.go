// Package config Чтение настроек из переменных окружения: обязательная без значения или неверное значение — ошибка,
// все ошибки — разом, чтобы приложение не стартовало с неполным конфигом
package config

import (
	"errors"
	"fmt"
	"net/url"
	"strconv"
	"strings"
	"time"
)

func New(getenv func(string) string) *Env {
	return &Env{getenv: getenv}
}

// Env Читает переменные и копит ошибки; итог — Err после чтения всех
type Env struct {
	getenv func(string) string
	errs   []error
}

// String Обязательная строка
func (e *Env) String(name string) string {
	value := strings.TrimSpace(e.getenv(name))
	if value == "" {
		e.errs = append(e.errs, fmt.Errorf("%s is required", name))
	}

	return value
}

// StringOr Необязательная строка: пусто — fallback
func (e *Env) StringOr(name, fallback string) string {
	if value := strings.TrimSpace(e.getenv(name)); value != "" {
		return value
	}

	return fallback
}

// URL Обязательный http(s)-адрес без хвостового «/»
func (e *Env) URL(name string) string {
	value := strings.TrimRight(e.String(name), "/")
	if value == "" {
		return ""
	}

	parsed, err := url.Parse(value)
	if err != nil || (parsed.Scheme != "http" && parsed.Scheme != "https") || parsed.Host == "" {
		e.errs = append(e.errs, fmt.Errorf("%s must be an http(s) URL", name))
	}

	return value
}

// Seconds Обязательная длительность целыми секундами, больше нуля
func (e *Env) Seconds(name string) time.Duration {
	raw := e.String(name)
	if raw == "" {
		return 0
	}

	return e.seconds(name, raw)
}

// SecondsOr Необязательная длительность целыми секундами: пусто — fallback, 0 допустим
func (e *Env) SecondsOr(name string, fallback time.Duration) time.Duration {
	raw := strings.TrimSpace(e.getenv(name))
	if raw == "" {
		return fallback
	}

	if raw == "0" {
		return 0
	}

	return e.seconds(name, raw)
}

// IntOr Необязательное целое больше нуля: пусто — fallback
func (e *Env) IntOr(name string, fallback int) int {
	raw := strings.TrimSpace(e.getenv(name))
	if raw == "" {
		return fallback
	}

	value, err := strconv.Atoi(raw)
	if err != nil || value <= 0 {
		e.errs = append(e.errs, fmt.Errorf("%s must be a positive integer", name))
	}

	return value
}

// BoolOr Необязательный флаг true/false: пусто — fallback
func (e *Env) BoolOr(name string, fallback bool) bool {
	raw := strings.TrimSpace(e.getenv(name))
	if raw == "" {
		return fallback
	}

	value, err := strconv.ParseBool(raw)
	if err != nil {
		e.errs = append(e.errs, fmt.Errorf("%s must be true or false", name))
	}

	return value
}

// Err Все ошибки чтения; nil — конфиг полный
func (e *Env) Err() error {
	return errors.Join(e.errs...)
}

func (e *Env) seconds(name, raw string) time.Duration {
	value, err := strconv.Atoi(raw)
	if err != nil || value <= 0 {
		e.errs = append(e.errs, fmt.Errorf("%s must be a positive number of seconds", name))

		return 0
	}

	return time.Duration(value) * time.Second
}
