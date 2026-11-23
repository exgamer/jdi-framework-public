package tariff

import "time"

const (
	keyPrefix = "parking-service:tariff:v2:" // v2 — поле IsActive; формат значения меняется — новая версия
	ttl       = 2 * time.Hour
	timeout   = 2 * time.Second
)
