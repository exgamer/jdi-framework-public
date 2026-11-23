# Links between domains

---

## Choosing an approach

| Situation | Approach |
|---|---|
| Service A needs domain B data | **workflow**: takes B's repositories/services directly and passes data to service A as its DTO/parameters (O-7) |
| Existence/validity check against domain B data | **workflow** (like `CreateTariffWorkflow`: the parking is checked before creating the tariff) |
| An operation writes to 2+ domains | **workflow** |
| Multi-step process (write → event → write in another domain) | workflow + outbox (see `patterns/outbox.md`) |
| The same operation is called from HTTP and a consumer | 2+ domains — workflow; one domain — the domain's Command/Query (callable from any entrypoint) |
| One domain, multi-step operation (many steps, dependencies, branches) | the domain's **Command** (change) / **Query** (read), not workflow: workflow — only for 2+ domains (`layers.md`, «How to choose»; G-1) |

## Rules

- A domain (Service, Command/Query) does not depend on another domain via repository, service, or an "own" interface onto another domain's service — `domain-cross-domain-access` (O-7). Of interfaces onto things outside its domain, the consumer keeps only an external system adapter or legacy outside domains (`integrations.md`): the domain declares the port, Infrastructure implements it. Interfaces of own repositories, sibling modules of own domain (O-6), transactions and system dependencies do not count (Go — slot `conventions`, `#consumer-interface`, `#interface-files`).
- No cycles between domains: A needs B and B needs A — the shared part goes to a workflow.
- A workflow gets domain repositories and services via the constructor — **directly, without services as intermediaries** (it is an aggregate, O-7). DB and cache — only via domain repositories; external system — via the domain port, if none — own workflow port interface (`layers.md`, «Dependencies»); no `gorm`/`DB::`/concrete clients in the workflow itself. A workflow does not call other workflows (`layers.md`, «Dependencies»).
- Transaction in a workflow — by the same rule as in a service: more than one modifying query — `patterns/transactions.md` (O-8).
- A domain does not import another domain's DTOs/entities to write — the workflow collects data and passes each domain its DTO.
- **A read-only subquery to another domain's table** (`EXISTS`/`JOIN` for filtering or selection) in own repository is allowed — with a comment naming the table owner; fields of the other table are not returned, the other domain's models and repositories are not used. Need domain B's data itself, writes to its tables or its business rule (existence as a rule, statuses) — workflow via B's repositories/services (AINA-2978). A sibling module's table of the **same** domain — a read-only `JOIN` may return its fields in a response, with a comment naming the owner module; writes — only via that module.
  ```
  // good: OrganizationRepository — organization where the user is an employee
  ->whereExists(fn ($q) => $q->selectRaw('1')->from('employees')   // User domain table, read only
      ->whereColumn('employees.organization_id', 'organizations.id')
      ->where('employees.user_id', $userId)->whereNull('employees.deleted_at'))
  // bad: OrganizationRepository uses EmployeeRepository or writes to employees
  ```

## Example (same meaning in two stacks)

Creating a tariff requires an existing parking (Catalog) — Billing knows nothing of Catalog:

- Go (reference example, slot `example`): `internal/workflows/billing/tariff/create_tariff_workflow.go` → `Exec(ctx, params)`: check `parkingRepository.GetByID` → in one `txManager.Exec` `tariffRepository.Create` and an outbox row (two modifying queries — O-8); the foreign key guards parking existence on write.
- PHP (reference example, slot `example`): `app/Workflows/Billing/Tariff/CreateTariffWorkflow.php` → `execute(NewTariffDto)`: check the partner (Identity) via `partnerRepository->getById` and its limit via `priceLimitRepository->getByPartnerId` → `tariffRepository->create` (one write — no transaction).
