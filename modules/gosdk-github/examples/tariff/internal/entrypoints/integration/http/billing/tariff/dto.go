package tariff

import "github.com/gin-gonic/gin"

// AuthMiddlewares Проверки машинного вызова партнёра; порядок в группе — ключ API, затем подпись
type AuthMiddlewares struct {
	// APIKey Дешёвый отказ до чтения тела и Redis
	APIKey    gin.HandlerFunc
	Signature gin.HandlerFunc
}
