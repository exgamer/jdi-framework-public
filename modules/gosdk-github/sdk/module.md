# internal/app/bootstrap — business module

Location: `internal/app/bootstrap/{domain}/{module}/module.go`

Path: `{domain}/{module}` (`billing/tariff`) or just `{module}` if no domain is needed.

Next to `module.go` — factories and config (contents — `../structure.md`, «Bootstrap / Application Layer»):
- `config.go` (env settings — external systems, limits, timeouts)
- `repositories_factory.go`
- `services_factory.go` (domain services, Commands and Queries)
- `workflows_factory.go` (if there are workflows — workflow assembly only, not in `services_factory.go`)
- `handlers_factory.go`
- `consumers_factory.go` (if there is a queue)

Console module — not here: `internal/console/bootstrap/{domain}/{module}/` with its own `module.go` (field `Console`) and `commands_factory.go` (`../structure.md`, «Entrypoint Layer»).

Reference example — `../examples/tariff/internal/app/bootstrap/billing/tariff/` (`config.go`, `workflows_factory.go`); console — `../examples/tariff/internal/console/bootstrap/billing/outboxtariffevent/` (`commands_factory.go`).

## Module.Init — assembly order

```
client (postgres DI), config (load{Name}Config)
  → repositoriesFactory
    → servicesFactory
      → workflowsFactory (repositoriesFactory, servicesFactory)
        → handlersFactory (servicesFactory, workflowsFactory) → router (http DI) → SetRoutes(a, router, handler, auth)
      → consumersFactory → GetConsumers(...) → reg.RegisterMultipleHandler(...)
      → commandsFactory → m.Console.AddCommand(...)   (console module only, internal/console/bootstrap/)
```

## Rules

- Modules depend on each other only in two forms: a ready object via DI (owner registers, consumer — `di.Resolve` in `Init`, owner earlier in `app.go`) and the owner's `Load{Name}()` setting — `../structure.md`, «Bootstrap module dependencies»
- `Name()` returns the module identifier string (unique within the app)
- No Rabbit — no consumers block
- DI only in `module.go` (`Init` and its own helpers, e.g. a topology declaration) — do not pass `a.Container` to factories, services or `SetRoutes` (`../structure.md`, «Bootstrap / Application Layer»)
- Routes are registered only via `SetRoutes` in `module.go`: router, its setup and auth middleware — in `Init`, passed to `SetRoutes` as arguments (`../structure.md`, «Bootstrap / Application Layer», «Module routes»)
- HTTP server — only via `HttpKernel`, not manually

## Template

```go
package tariff

import (
	"github.com/exgamer/gosdk-core/pkg/app"
	httpDI "github.com/exgamer/gosdk-http-core/pkg/di"
	postgresDI "github.com/exgamer/gosdk-postgres-core/pkg/di"

	tariffhttp "example.com/parking-service/internal/entrypoints/admin/http/billing/tariff"
)

type Module struct{}

func (m *Module) Name() string {
	return "tariff"
}

func (m *Module) Init(a *app.App) error {
	client, err := postgresDI.GetDefaultPostgresConnection(a.Container)
	if err != nil {
		return err
	}

	integrationsConfig, err := loadIntegrationsConfig()
	if err != nil {
		return err
	}

	repositoriesFactory := newRepositoriesFactory(client, integrationsConfig)
	servicesFactory := newServicesFactory(repositoriesFactory)
	workflowsFactory := newWorkflowsFactory(repositoriesFactory, servicesFactory)
	handlersFactory := newHandlersFactory(servicesFactory, workflowsFactory)

	router, err := httpDI.GetRouter(a.Container)
	if err != nil {
		return err
	}

	tariffhttp.SetRoutes(a, router, handlersFactory.TariffHandler, adminAuth)

	return nil
}
```

`adminAuth` — the context's auth middleware, built in `Init` (reference example — `adminmiddleware.JWTAuthMiddleware(adminService)`, service — `di.Resolve`).

## Template with Rabbit consumers

```go
func (m *Module) Init(a *app.App) error {
	client, err := postgresDI.GetDefaultPostgresConnection(a.Container)
	if err != nil {
		return err
	}

	repositoriesFactory := newRepositoriesFactory(client)
	servicesFactory := newServicesFactory(repositoriesFactory)
	handlersFactory := newHandlersFactory(servicesFactory)

	router, err := httpDI.GetRouter(a.Container)
	if err != nil {
		return err
	}

	cityhttp.SetRoutes(a, router, handlersFactory.CityHandler, adminAuth)

	consumersFactory := newConsumersFactory(servicesFactory)
	consumers := cityconsumer.GetConsumers(consumersFactory.CityConsumer)

	reg, err := rabbitDI.GetRabbitConsumersRegistry(a.Container)
	if err != nil {
		return err
	}

	reg.RegisterMultipleHandler(consumers)

	return nil
}
```
