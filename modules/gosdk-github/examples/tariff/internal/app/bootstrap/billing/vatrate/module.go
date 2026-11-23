package vatrate

import (
	"github.com/exgamer/gosdk-core/pkg/app"
	"github.com/exgamer/gosdk-core/pkg/di"
	httpDI "github.com/exgamer/gosdk-http-core/pkg/di"
	postgresDI "github.com/exgamer/gosdk-postgres-core/pkg/di"

	admindomain "example.com/parking-service/internal/domains/identity/admin"
	vatratehttp "example.com/parking-service/internal/entrypoints/admin/http/billing/vatrate"
	adminmiddleware "example.com/parking-service/internal/entrypoints/admin/http/middleware"
)

// Module Модуль ставок НДС; *admindomain.Service берёт из DI — регистрируется после модуля auth
type Module struct {
}

func (m *Module) Name() string {
	return "vatrate"
}

func (m *Module) Init(a *app.App) error {
	postgresClient, err := postgresDI.GetDefaultPostgresConnection(a.Container)
	if err != nil {
		return err
	}

	adminService, err := di.Resolve[*admindomain.Service](a.Container)
	if err != nil {
		return err
	}

	repositoriesFactory := newRepositoriesFactory(postgresClient)
	servicesFactory := newServicesFactory(repositoriesFactory)
	handlersFactory := newHandlersFactory(servicesFactory)

	router, err := httpDI.GetRouter(a.Container)
	if err != nil {
		return err
	}

	vatratehttp.SetRoutes(a, router, handlersFactory.VatRateHandler, adminmiddleware.JWTAuthMiddleware(adminService))

	return nil
}
