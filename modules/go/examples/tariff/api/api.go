// Package api Документация API: swagger.json и swagger.yaml генерирует swag по аннотациям обработчиков (README, «API»)
package api

import _ "embed"

// SwaggerJSON Схема OpenAPI для отдачи по /swagger/doc.json, когда документация включена
//
//go:embed swagger.json
var SwaggerJSON []byte
