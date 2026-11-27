# FastAPI reference example: tariff

A FastAPI service slice written strictly per the framework rules (core, modules `backend`, `python`, `fastapi`). It is a **sample of form**: when unsure how to shape a file or where to put code in a FastAPI project, look here; details (field names, business rules) — from the project's neighboring module. Domain, API and codes are the same as in the reference examples of modules `go` and `laravel` (the same slice in those stacks).

- Package — `src/parking_service/` (src layout, hatchling), Python 3.14 (`.python-version`, `requires-python`), uv with `uv.lock`. Dependencies: FastAPI, Pydantic v2 + pydantic-settings, SQLAlchemy 2.1 async + asyncpg, Alembic, httpx, PyJWT, structlog, prometheus-client; tests — pytest, pytest-asyncio 1.x, Testcontainers. No DI container: the composition root is hand-written (`bootstrap/container.py`), the HTTP edge takes dependencies by `Depends`.
- Scope — module `billing/tariff`: admin tariff CRUD with administrator permissions and partner scope, transitions "default" (transaction) and "deactivated", one external HTTP service (`cityparking/pricelimits`), migrations, unit, API and integration tests; minimal module `billing/vatrate` — the sample of the skeleton generator (`tools/gen/gen.py`, slot `structure.sample`). No broker, outbox, cache or integration API.
- When a rule changes — update the example and run the checks below.

## Purpose and responsibility

The service stores parking partners' tariffs and gives the admin panel operations on them: list, view, create, partial update, set default tariff, deactivate. An administrator sees and changes only their partners' tariffs (super-admin — all). Authentication — RS256 JWT of an external auth service; administrators, their permissions and partners — tables `identity.*`. Partner price limit — external cityparking registry. VAT rates — a reference book without an owner.

## API

- Schema — FastAPI's OpenAPI, served at `GET /swagger/doc.json` only with `SWAGGER_ENABLED=true` (no UI; off in production). Every route declares its error responses (`responses=documented(...)`).
- Admin routes — `/admin/v1/tariffs…`, `/admin/v1/vat-rates…`.
- Response format: record — `{"data": {…}}`, list — `{"data": […], "meta": {"page", "per_page", "total"}}`, error — `{"error": {"code", "message", "fields"}}` (`fields` — only for 422).
- Codes: unparsable body, not one JSON object, a repeated key — 400; field format and business rule — 422; path id ≤ 0, not a number or larger than `bigint` — 422 on the path parameter; another partner's tariff — 404; another partner's `partner_id` in query or body — 403; no or bad token — 401; no permission — 403; body over 1 MB — 413; not JSON — 415; unknown route — 404, wrong method — 405 with `Allow` of every route of the path; registry responded with an error or garbage — 502, unavailable — 503, timed out — 504; an unhandled error — 500 without details. All responses — `X-Content-Type-Options: nosniff`, `X-Request-ID` (accepted when of a safe form, else new).
- PATCH: a field not sent is not changed (`model_fields_set` → `UNSET` of the domain `Patch`); `null` — 422 (the fields are not nullable).
- `/health/live`, `/health/ready`, `/metrics` — without authentication, closed from outside at the ingress.

## Local run

```sh
cp .env.example .env              # fill in JWT_PUBLIC_KEY_BASE64 and addresses
set -a; . ./.env; set +a
uv sync --frozen
uv run --frozen alembic upgrade head        # DB schema; roll back the last one — alembic downgrade -1
uv run --frozen uvicorn parking_service.bootstrap.app:create_app --factory
```

A required setting missing or invalid — the service does not start and logs all problems at once (`bootstrap/settings.py`).
New migration: `uv run alembic revision --rev-id "$(date -u +%Y_%m_%d_%H%M%S)" -m "create <table> table"` — the revision id is the dated file name.

## Checks

```sh
uv run --frozen pytest -m "not integration"     # unit + API: no Docker, no network
uv run --frozen pytest -m integration           # Postgres: TEST_DATABASE_URL (a DB with «test» in its name) or Testcontainers
python3 <framework>/tools/lint/lint.py python .  # ruff, mypy strict, import-linter layer contracts, line rules
<framework>/modules/fastapi/py-check/run.sh      # the stand: the same tests in a container with Postgres
```

Without `TEST_DATABASE_URL` and Docker the integration tests are skipped with a reason. The project's own `[tool.ruff]` and `[tool.mypy]` (strict, pydantic plugin) are for the editor; the gate is `lint.py python`.

## Deploy

- Image — `Dockerfile` (multi-stage by the uv guide: dependencies by `uv.lock` with `--frozen`, then the code; non-root user, no uv in the final image): `docker build .`.
- **Rollout:** `docker run --rm <image> alembic upgrade head` — a separate run before the code rollout, never at server start.
- **Rollback:** code first, then `alembic downgrade -1` one version at a time. Rolling back `2026_10_27_100100` drops `billing.tariffs` with its data — only if the loss is accepted.
- Shutdown: uvicorn waits for in-flight requests up to 20 s (`--timeout-graceful-shutdown`), then lifespan closes the registry client and the DB pool.

## What is where and which rule it shows

| File | What it shows |
|---|---|
| `common/currency.py` | shared glossary of two domains: `Currency(StrEnum)`, compared by member |
| `common/errors.py` | error kinds without transport: `NotFoundError` (404), `RuleViolationError` (422), `FieldsError` (422 with fields) |
| `common/unset.py` | `UNSET` — «not sent» of a partial update, distinct from `None` |
| `domains/billing/tariff/entity.py` | dataclass with private state `_is_default`/`_is_active`, `can_make_default()`/`make_default()`, `can_deactivate()`/`deactivate()`; `Tariff.new` sets the initial state, `Tariff.restore(…, state=TariffState)` — from storage |
| `domains/billing/tariff/dto.py` | `PartnerScope` (default — nobody, «all» only by `everyone()`), `Search`, `Paginated`, `Patch` with `UNSET` |
| `domains/billing/tariff/repository.py` | ports as `Protocol` at the consumer: repository (None — not found), `TariffUnitOfWork`, `PriceLimitRepository` |
| `domains/billing/tariff/service.py`, `commands.py` | read with scope, write by id; patch invariants before reading; a command per transition; `SetDefaultTariff` — old flag cleared and new set in one transaction, a flag cleared concurrently is not an error; `DeactivateTariff` — one conditional UPDATE; the use case commits |
| `domains/billing/tariff/validator.py` | value invariants — pure functions, an error per field at once |
| `domains/identity/admin/` | `AdminAuthService.authenticate`: guard, revoked admin, permissions and partners read per request in its own short Unit of Work (closed before the route body); ports `AdminRepository`, `AdminUnitOfWorkFactory`, `TokenVerifier` |
| `domains/identity/partner/` | minimal foreign domain: read-only partner |
| `workflows/create_tariff_workflow.py` | two domains: invariants first, own DB before the external registry, missing or inactive partner — 422 on `partner_id`, one write, its own narrow Unit of Work protocol; a Unit of Work factory: the partner read closes before the registry call (no open transaction), the write — a new unit |
| `infrastructure/postgres/base.py` | `DeclarativeBase` with the constraint naming convention (`_index`, `_unique`, `_foreign`, `_check`) |
| `infrastructure/postgres/uow.py` | Unit of Work owns the `AsyncSession`: repositories over one session, `commit` by the use case, rollback and close on exit |
| `infrastructure/postgres/billing/tariff/` | ORM model apart from the entity, mapper; one statement per method, scope in WHERE, empty scope — no query, transitions — conditional UPDATE … RETURNING (none — `TariffStateChangedError`), the unique index name → `DefaultTariffTakenError` |
| `infrastructure/postgres/database.py` | pool with `pool_pre_ping`, pool timeout, `statement_timeout` per connection, `expire_on_commit=False`; readiness `SELECT 1` |
| `infrastructure/http/client.py`, `cityparking/pricelimits/` | one shared `httpx.AsyncClient` per service (timeout, limits, no redirects), typed upstream errors, `X-Request-ID` forwarded, body parsed into a Pydantic model; 404 — no limit (None) |
| `infrastructure/jwt/identity/admin/verifier.py` | PyJWT with an algorithm allowlist (`RS256`), `exp` and `sub` required, leeway from settings; the key parsed at start |
| `entrypoints/http/` | shared edge: pure ASGI middleware (request id, nosniff, log and metrics by route template, 500 in API format; body limit 413), `require_json` (415/400), page bounds, response models, dependency stubs the composition root overrides |
| `entrypoints/admin/http/router.py` | the audience router: `current_admin` on it — a new route is protected by default; the context routers included here |
| `entrypoints/admin/http/auth/` | `current_admin` (JWT → 401), `require(permission)` on every route (403), `partner_scope`, `ensure_partner_allowed` (403) |
| `entrypoints/admin/http/billing/tariff/` | thin router: parse → mapper → one call → response; `schemas.py` — separate Create/Update/Read, `extra="forbid"`, bounds and strict ints; `mapper.py` — explicit fields, no `**model_dump()`; `dependencies.py` — use cases from the request's Unit of Work (`Depends(…, scope="function")`: the session closes before the response), the workflow — from the Unit of Work factory |
| `entrypoints/system/http/health/` | liveness without dependencies, readiness — DB ping with timeout, 503 without the cause, the cause to the log |
| `bootstrap/settings.py` | pydantic-settings, `SecretStr`, URL normalized, all problems at once; migrations read only the DB |
| `bootstrap/app.py`, `container.py`, `errors.py`, `logging.py` | app factory + lifespan (pool, client, dispose), composition root, one error table, structlog JSON with `request_id` |
| `migrations/` | Alembic, async env, dated revision ids, a separate command; every migration has `downgrade` (the first revision of a schema drops it); the first revision of a context creates its tables together |
| `tests/unit`, `tests/api`, `tests/integration` | fakes in memory (`tests/fakes.py`), JWT keys and data builders (`tests/support.py`); API through `httpx.ASGITransport` with `dependency_overrides`; integration marked, Postgres by `TEST_DATABASE_URL` or Testcontainers, each test rolled back, migrations down and up |
