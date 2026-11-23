package main

import (
	"time"

	"example.com/parking-service/pkg/config"
	"example.com/parking-service/pkg/sqldb"
)

// serverConfig Настройки сервиса из env (.env.example)
type serverConfig struct {
	HTTPAddr           string
	Database           sqldb.Settings
	JWTPublicKey       string
	JWTGuardName       string
	JWTLeeway          time.Duration
	CityparkingBaseURL string
	CityparkingTimeout time.Duration
	// SwaggerEnabled Отдавать схему API; на проде не включать
	SwaggerEnabled bool
}

// loadConfig Нет обязательной настройки или значение неверно — ошибка со всеми проблемами, сервис не стартует
func loadConfig(getenv func(string) string) (serverConfig, error) {
	env := config.New(getenv)

	cfg := serverConfig{
		HTTPAddr: env.StringOr("HTTP_ADDR", ":8080"),
		Database: sqldb.Settings{
			DSN:             env.String("DATABASE_URL"),
			MaxOpenConns:    env.IntOr("DATABASE_MAX_OPEN_CONNS", 20),
			MaxIdleConns:    env.IntOr("DATABASE_MAX_IDLE_CONNS", 5),
			ConnMaxLifetime: env.SecondsOr("DATABASE_CONN_MAX_LIFETIME_SECONDS", 30*time.Minute),
		},
		JWTPublicKey:       env.String("JWT_PUBLIC_KEY_BASE64"),
		JWTGuardName:       env.String("JWT_GUARD_NAME"),
		JWTLeeway:          env.SecondsOr("JWT_LEEWAY_SECONDS", 30*time.Second),
		CityparkingBaseURL: env.URL("CITYPARKING_BASE_URL"),
		CityparkingTimeout: env.Seconds("CITYPARKING_TIMEOUT_SECONDS"),
		SwaggerEnabled:     env.BoolOr("SWAGGER_ENABLED", false),
	}

	return cfg, env.Err()
}
