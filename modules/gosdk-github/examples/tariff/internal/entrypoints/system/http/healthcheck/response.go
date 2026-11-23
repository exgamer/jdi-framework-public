package healthcheck

import "github.com/exgamer/gosdk-http-core/pkg/structures"

// statusData Состояние сервиса в ответе
type statusData struct {
	Status string `json:"status"`
	// Version Версия сборки: по ней видно, какой релиз отвечает
	Version string `json:"version"`
}

type statusResponse struct {
	structures.Response[statusData]
}
