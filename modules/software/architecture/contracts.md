# Interfaces and contracts

Digest of `INTERFACE-AND-CONTRACT-REGULATION.md`. Shared by any development; where interfaces and where scenario — `modularity.md`, «Where interfaces, where scenario».

---

## An interface is needed if any holds

1. More than one implementation (existing or really planned).
2. Layer boundary (domain ↔ infrastructure, service ↔ external API, screen ↔ data source).
3. Dependency on the outside world (DB, network, queue, time, UUID, platform).
4. Substitution needed in business-logic tests.

Examples: Repository, HTTP/gRPC client, Publisher, Cache, TxManager, Clock.

## No interface needed

- One implementation that will not change.
- Internal business logic (Service, UseCase). **By default services have no interface** — the constructor returns a concrete type (Go: slot `conventions`, `#constructor-concrete`). **PHP is the exception:** `{E}ServiceInterface` for every service (slot `conventions`, `#interfaces`) — DI binding via `definitions.php` and mocking in neighbors' unit tests.
- "Just in case".

Exception — external system port: the consumer declares the interface, an edge adapter implements it; which layer declares the port and where the adapter lives — the direction's slot `architecture` (server — topics `layers`, «Dependencies», `integrations`, `cross-domain`).

## Form

- The **consumer** declares the interface, not the implementation (the direction's exception — where the port is). Minimum methods — only what is actually called.
- 1–5 methods — normal, 6–10 — reconsider, 10+ — decompose. Count only **own** methods, not those inherited from an SDK base interface (CRUD). A guide, not a finding by itself.
- No leaking implementation details: ORM types, HTTP models, behavior flags.

## What a contract fixes

Purpose · input (required/optional) · output · errors · guarantees (idempotency, ordering, consistency) · non-functional (timeouts, retries, limits).

<a id="wire-format"></a>**Wire format** — the same on both sides of any link (server to server, app to server): times — ISO 8601 in UTC or with an offset; money — minor units or a decimal string, with the currency code; identifiers — normalized by one rule (core `#format-once`).

## External integrations

- The contract is documented (OpenAPI / AsyncAPI / JSON Schema).
- External API DTOs are not mixed with domain models — a mapper is mandatory (`integration-without-dto`).
- A contract change that breaks an existing consumer — only on the user's answer; an addition that breaks no one (new response field, optional parameter, new endpoint) — without asking. What counts as a change and the options — `approaches/process/impact-analysis.md`, «Backward compatibility» (O-29).

## Mocks in tests

Details — `approaches/process/testing.md`.

Mock: Repository, external system adapters (`…Repository`/`…Notifier`), message bus, Clock/UUID. Do not mock: UseCase, mappers, validators. Business services: in Go — not mocked (concrete type, test via repository fakes); in PHP — allowed via `ServiceInterface` when testing a workflow or Command, not the service itself.
