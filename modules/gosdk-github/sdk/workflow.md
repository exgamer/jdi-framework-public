# Workflow layer

Path: `internal/workflows/{domain}/{module}/` (like all layers except Bootstrap — `structure.md`, «Directory structure»; reference example — `../examples/tariff/internal/workflows/billing/tariff/`).

Examples: `internal/workflows/billing/tariff/` (reference example `modules/gosdk-github/examples/tariff`); project without domains — `internal/workflows/tariff/`

## Rules

- Workflow orchestrates several domains — logic within one domain goes to a domain Command/Query
- May hold complex business logic needing coordination of several domains
- Gets repository interfaces (Repository/CacheRepository) and domain services via the constructor directly, as the scenario needs (O-7); inside `txManager.Exec` — only repositories from the arguments, a service writes outside the transaction (O-8, `infra/postgres.md`)
- **Self-contained** — does not call other workflows (`workflow-calls-workflow`), holds its own aggregate logic; logic shared by two workflows — into domains: `../../backend/architecture/layers.md`, «Service, Command/Query, Workflow» → «Dependencies»; helpers — `core/style.md`, «Code form» (repeated steps in workflows are allowed, O-25)
- DB tables always belong to a domain (`../../backend/architecture/layers.md`, «Dependencies»); Go violation tag — `service-direct-db-query` (`../review-checks.md`)
- **Own dependency interfaces — as for a domain service**, in group files (`../conventions.md` item 12): `tx_manager.go` — transactions, `repository.go` — external system port as a data source, `system.go` — system deps and send port (SMS, events) — by the criterion of item 12. Conditions (do not duplicate the domain, move on the second consumer, port types, call outside the transaction, `workflow-duplicates-domain-port`) — `../../backend/architecture/layers.md`, «Dependencies»; in Go: move into the domain's `repository.go` or `system.go` per item 12, types — from the domain or `internal/common`, not from `infrastructure/` and not from the workflow's `dto.go`
- Knows nothing of HTTP, entrypoint and infrastructure: an external system — only via a port interface, implementation — adapter in Infrastructure (`../../backend/architecture/integrations.md`)
- One workflow — one use case; do not combine operations
- Entry method — `Exec`, the only exported method; a second operation — a separate workflow (`structure.md`, «Workflow Layer»)
- Infrastructure — only via interfaces (repositories, external system ports, transactions), not concrete implementations (`*tariffpostgres.Repository`, `*pricelimits.Repository`). Domain services and Commands — concrete types (`*tariff.Service`), no own interface for them: the workflow test builds them over repository fakes (`../../software/architecture/contracts.md`, «Mocks in tests»)
- Business errors via `AppException` (`exceptions.md`)
- Test next to the file: `{specific_action}_workflow_test.go`
- **Transaction — when the scenario makes more than one modifying query**; one query — without (except for a `FOR UPDATE`/`FOR SHARE` lock — basis: «Concurrency» in `design.md`); pre-write checks stay outside the transaction, the race is closed per `../../backend/patterns/concurrency.md`. `TxManager` — in `tx_manager.go` next to the workflow; rule — `../../backend/patterns/transactions.md` (O-8), mechanics — `infra/postgres.md`, example — `examples/tariff/internal/workflows/billing/tariff/`

## File naming

| What | File |
|-----|------|
| Orchestrator | `{specific_action}_workflow.go` |
| Input/output data | `dto.go` |
| Transaction interface | `tx_manager.go` |
| External system port as a data source (if the domain lacks it) | `repository.go` |
| System dependencies and send port (`Clock`, `IDGenerator`, SMS) | `system.go` |

File name — specific action + `_workflow` suffix: `calculate_session_debt_workflow.go`, not `workflow.go` nor `calculate_session_debt.go` (regulation `BACKEND_ARCHITECT-GO`).

No `_command`/`_query` suffix in the workflow layer (decision G-1): a cross-domain scenario — `*_workflow.go` (`create_tariff_command.go` → `create_tariff_workflow.go`); a large single-domain operation is a domain Command/Query (`sdk/domain.md`), not in `workflows/`; outbox delivery — Command of the outbox domain (`../../backend/patterns/outbox.md`).

Assembled in `internal/app/bootstrap/{module}/workflows_factory.go`, not `services_factory.go`.

## dto.go

```go
package tariff

type CalculateSessionDebtParams struct {
	ParkingID    uint
	LicensePlate string
}
```

## Workflow template

Type — specific action + `Workflow` suffix, constructor — `New{Action}Workflow` (reference example — `CreateTariffWorkflow`, `../examples/tariff/internal/workflows/billing/tariff/create_tariff_workflow.go`).

```go
package tariff

type CalculateSessionDebtWorkflow struct {
	tariffRepository       tariffdomain.Repository
	sessionRepository      sessiondomain.Repository
	tariffCacheRepository  tariffdomain.CacheRepository
	sessionCacheRepository sessiondomain.CacheRepository
}

func NewCalculateSessionDebtWorkflow(
	tariffRepository tariffdomain.Repository,
	sessionRepository sessiondomain.Repository,
	tariffCacheRepository tariffdomain.CacheRepository,
	sessionCacheRepository sessiondomain.CacheRepository,
) *CalculateSessionDebtWorkflow {
	return &CalculateSessionDebtWorkflow{
		tariffRepository:       tariffRepository,
		sessionRepository:      sessionRepository,
		tariffCacheRepository:  tariffCacheRepository,
		sessionCacheRepository: sessionCacheRepository,
	}
}

func (w *CalculateSessionDebtWorkflow) Exec(ctx context.Context, params *CalculateSessionDebtParams) (*int, error) {
	// coordination across domains
}
```

## Difference from Command/Query

| | Command/Query | Workflow |
|---|---|---|
| Location | `internal/domains/{domain}/` | `workflows/{domain}/{module}/` |
| Scope | one domain | several domains |
| Method | `Exec` | `Exec` |
