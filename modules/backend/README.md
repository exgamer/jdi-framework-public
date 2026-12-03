# backend

Direction module "server" (`kind: "direction"`, `core/modules.md`, «Direction module»): any server stack, not outside a server. Manifest — `module.json`. Attached via `requires` of the language module (`go`, `php` → `backend`); itself stands on `software` (shared by all development: modules and boundaries, dependencies inward, interfaces and contracts, shared glossary) and follows it in the chain: its layers are read before the language, framework and SDK layers. Task process, git, MR, tests, impact analysis, refactor, bug fix, self-check and roles live in the core, not here.

- `architecture/` — service architecture, topics of slot `architecture` (map, declared by `software`, assembly `replace` by key): `layers.md` — five layers and dependency direction, `entity.md` — entity and state transition, `rest-api.md` — API rules, `cross-domain.md` — access between domains, `integrations.md` — external system adapters, `service.md` — mandatory in any service. The five layers are untouchable: only a stack module weakens a rule, via `overrides`, where it says "overridable by a module" (`layers.md`, `#domain-no-infra`).
- `patterns/` — server patterns, slot `patterns` (map): transactions, concurrency, async, outbox, idempotency, cache, performance, migrations, payments.
- `checklist.md` — direction checklist (slot `checklist`, layer after `software`): layers and code placement, transactions and side effects, API, concurrency and performance, owner scope, migrations; read together with the core checklist `core/checklist.md`.
- `review-tags.md` — direction tags with levels (slot `review.tags`, layer after `software`); shared tags and level rules — `approaches/process/review-tags.md`.
- `security.md` — server measures by topic and their tags (slot `security`, first layer); security process, threat model, level rules, secrets and logs — `approaches/process/security.md`.

Role signs (`signs`, `core/modules.md`, «Module»): server dependencies of a root `package.json` — `express`, `fastify`, `koa`, `@nestjs/core`, `hapi`; a system audit gives a Node clone without a stack module the role `backend` by them (only server signs — `backend`, client signs too — `frontend` with «confirm»). A Node stack module adds its own signs to its manifest.

Own slots (`declares`): stack layer layout — `structure.layers`, `structure.layer-contents`, `structure.registration`, `structure.migration-map` (filled by stack modules); service agreements — `org.service`, `org.api` (filled by the organization module).
