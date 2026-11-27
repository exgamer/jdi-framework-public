# FastAPI application structure

Layout of a FastAPI service (Pydantic v2, SQLAlchemy 2 async, Alembic, PostgreSQL). Layers and dependencies — `../backend/architecture/layers.md`; packaging, `src/` layout, pytest basics — `../python/structure.md`. The package name below — `parking_service`; a project uses its own.

---

<a id="layers"></a>
## Layers and dependencies

A layer is a subpackage of `src/<package>/`; an import is a dependency. Directions — `../backend/architecture/layers.md`, «Dependency direction».

| Package | Imports | Does not import |
|---|---|---|
| `domains.<context>.<module>` | the language, `common`, its context's `common` | other contexts, sibling modules, `workflows`, `infrastructure`, `entrypoints`, `bootstrap`; `fastapi`, `starlette`, `sqlalchemy`, `httpx`, `pydantic`, `alembic` |
| `workflows` | `domains`, `common` | other workflows, `infrastructure`, `entrypoints`, `bootstrap`; the same frameworks |
| `infrastructure` | `domains` (entities, Protocols, errors), `common`, SQLAlchemy, httpx | `workflows`, `entrypoints`, `bootstrap` |
| `entrypoints` | `domains`, `workflows`, `common`, FastAPI, Pydantic | `infrastructure` — a response gets a domain object, not an ORM model; `bootstrap` |
| `common` | the language | every other layer, every framework |
| `bootstrap` | everything | — |

Checked by import-linter (`tools/lint/lint.py python`, profile `fastapi`, `lint/RULES.md`): the config is built from this table, the project's own config is not read.

<a id="layer-contents"></a>
## What each layer holds

One file per role; a file holds its module's types of that role.

- **Domain** `domains/<context>/<module>/`:
  - `entity.py` — a `@dataclass` entity: stateless fields public, state private (`_status`) with a read property; transitions — `can_x()` and `x()` methods; the initial state — the classmethod `Tariff.new(...)`; loading from storage — the classmethod `Tariff.restore(..., state=...)`, called by the mapper.
  - `repository.py` — `typing.Protocol` of the repository and of external system ports: not found — `None`; a transition — a conditional UPDATE, no row — the module's state-changed error; the module's `UnitOfWork` Protocol (the repositories its use cases open, `commit()`).
  - `service.py` — `<Entity>Service`: use cases; gets the request's UoW and ports in `__init__` (a UoW factory — `conventions.md#after-commit`).
  - `dto.py` — `@dataclass(frozen=True, slots=True)` commands and results; owner scope — a type with an explicit `all` flag (`../backend/architecture/layers.md`, «Measures by layer»).
  - `errors.py` — the module's exceptions on the context's base error (`../python/conventions.md#exceptions`).
  - `enums.py` — `StrEnum` values; optional `commands.py` (one big operation), `validator.py` (input values, no I/O).
- **Workflow** `workflows/<name>_workflow.py` — one class, `async def execute(command)`, only for two or more contexts; its own `UnitOfWork` Protocol in the same file, a factory of it with an external call (`conventions.md#after-commit`).
- **Infrastructure**:
  - `infrastructure/postgres/` shared: `base.py` — `DeclarativeBase` with `MetaData(naming_convention=...)`; `database.py` — the engine and the `async_sessionmaker`; `uow.py` — the Unit of Work (owns the `AsyncSession`, rolls back on exit); `errors.py` — the violated constraint name of an `IntegrityError` (`conventions.md#unique`); `registry.py` — every model imported for Alembic autogenerate.
  - `infrastructure/postgres/<context>/<module>/` — `models.py` (SQLAlchemy `Mapped[...]` table mapping, separate from the entity), `repository.py` (implements the Protocol; one statement per method), `mapper.py` (row ↔ entity).
  - `infrastructure/http/<provider>/<product>/` — an external service adapter over the shared `httpx.AsyncClient`: the endpoint and the response parsing; `infrastructure/http/client.py` — building the shared client.
  - `infrastructure/<tech>/<context>/<module>/` — another technology (a JWT verifier, a broker).
- **Entrypoint** `entrypoints/<audience>/http/<context>/<module>/`:
  - `router.py` — an `APIRouter`; a thin route: schema → mapper → one call → response schema;
  - `schemas.py` — Pydantic `Create`, `Update`, `Read` models (`conventions.md#schemas`);
  - `mapper.py` — schema → DTO, entity → `Read`;
  - `dependencies.py` — `Annotated[..., Depends(...)]` aliases that build the service from the request's Unit of Work; an infrastructure port — a stub the composition root replaces (`app.dependency_overrides`): the edge imports no `infrastructure` and no `bootstrap`.
  - Shared per audience — `entrypoints/<audience>/http/router.py` (the audience router, `conventions.md#auth-router`) and `entrypoints/<audience>/http/auth/` (authentication and permission dependencies, the permission enum). Shared by every audience — `entrypoints/http/` (the response and error body, pagination, path parameters, request id and other middleware, `wiring.py` — the dependency stubs: the request's UoW, the UoW factory). Service endpoints — `entrypoints/system/http/health/`.
- **`common/`** — the shared business glossary: enums and value types two or more contexts need; the error kinds the edge maps to codes (`errors.py`); the «not sent» marker of a partial update (`unset.py`).
- **`bootstrap/`** — `settings.py` (pydantic-settings), `app.py` (the app factory with `lifespan`, the audience routers included), `container.py` (the composition root: engine, `async_sessionmaker`, the request's UoW and the UoW factory, HTTP clients, the providers for the edge's stubs), `errors.py` (one exception handler table).

<a id="paths"></a>
## Path layout

```
pyproject.toml  uv.lock  .python-version  alembic.ini  Dockerfile  .env.example
migrations/                 env.py, versions/<YYYY_MM_DD_HHMMSS>_<what_it_does>.py
src/parking_service/
  bootstrap/                settings.py, app.py, container.py, errors.py
  common/
  domains/<context>/<module>/
  workflows/<name>_workflow.py
  infrastructure/postgres/  base.py, database.py, uow.py, errors.py, registry.py, <context>/<module>/
  infrastructure/http/      client.py, <provider>/<product>/
  entrypoints/http/         shared HTTP mechanics
  entrypoints/<audience>/http/router.py, auth/, <context>/<module>/
  entrypoints/system/http/health/
tests/unit/  tests/integration/  tests/api/  tests/fakes.py  tests/support.py  conftest.py
```

<a id="paths-table"></a>

| What | Path |
|---|---|
| Domain module | `src/<package>/domains/<context>/<module>/` |
| Shared among modules of one context | `src/<package>/domains/<context>/common/` |
| Shared business glossary | `src/<package>/common/` |
| Workflow | `src/<package>/workflows/<name>_workflow.py` |
| ORM model, repository, mapper | `src/<package>/infrastructure/postgres/<context>/<module>/` |
| Declarative base, engine, Unit of Work, constraint names, model registry | `src/<package>/infrastructure/postgres/{base,database,uow,errors,registry}.py` |
| External service client | `src/<package>/infrastructure/http/<provider>/<product>/` |
| Another technology adapter | `src/<package>/infrastructure/<tech>/<context>/<module>/` |
| Routes, schemas, mapper, dependencies | `src/<package>/entrypoints/<audience>/http/<context>/<module>/` |
| Audience router (authentication on it) | `src/<package>/entrypoints/<audience>/http/router.py` |
| Authentication, permissions | `src/<package>/entrypoints/<audience>/http/auth/` |
| HTTP mechanics of every audience | `src/<package>/entrypoints/http/` |
| Health | `src/<package>/entrypoints/system/http/health/` |
| Settings, app factory, composition root, error handlers | `src/<package>/bootstrap/` |
| Migrations | `migrations/versions/` |
| Tests | `tests/{unit,integration,api}/`, fakes — `tests/fakes.py`, keys and data builders — `tests/support.py` |

`<audience>` — `admin`, `client`, `integration`; service endpoints — `system`. `<context>` and `<module>` — lower case, one word where possible (`billing/tariff`, `billing/vatrate`).

<a id="new-module"></a>
## New module

**Required:**
- [ ] `domains/<context>/<module>/` — `entity.py`, `repository.py`, `service.py`, `dto.py`, `errors.py`
- [ ] `infrastructure/postgres/<context>/<module>/` — `models.py`, `repository.py`, `mapper.py`; the model in `registry.py`, the repository in `SqlAlchemyUnitOfWork`
- [ ] `entrypoints/<audience>/http/<context>/<module>/` — `router.py`, `schemas.py`, `mapper.py`, `dependencies.py`; the router in the audience router `entrypoints/<audience>/http/router.py`
- [ ] a new infrastructure port — a stub in `dependencies.py`, its provider in `bootstrap/container.py`; a new permission — a value of the audience's permission enum
- [ ] a migration `migrations/versions/<YYYY_MM_DD_HHMMSS>_<what_it_does>.py` if the schema changes (`conventions.md#alembic`)
- [ ] a new setting — a field of `bootstrap/settings.py` and a line in `.env.example`
- [ ] tests — `tests/unit/` with fakes, `tests/integration/` for the repository, `tests/api/` for the routes

**As needed:**
- [ ] `enums.py`, `commands.py`, `validator.py` in the domain; the context's `common/` — code two modules of the context share
- [ ] `infrastructure/http/<provider>/<product>/` — an external service on the shared client
- [ ] `workflows/<name>_workflow.py` — a scenario of two or more contexts

<a id="tests"></a>
## Tests

pytest basics, markers, skip with a reason — `../python/structure.md#tests`.

- `tests/unit` — domain, workflows, mappers, adapters. Dependencies — fakes by Protocol in `tests/fakes.py` (a module's own — `fakes.py` next to its tests): an in-memory repository and UoW with the semantics of Postgres (scope, conditional transitions, unique constraint → the same error); an external client — `httpx.MockTransport`.
- `tests/integration` (marker `integration`) — repositories, the UoW and migrations on Postgres: a Testcontainers container per session, or `TEST_DATABASE_URL`; none — skip with a reason. Migrations run once per session (`alembic upgrade head` from the test). Each test runs in an outer transaction with `join_transaction_mode="create_savepoint"`; the test rolls it back at the end.
- `tests/api` — routes through the whole app: `httpx.AsyncClient(transport=httpx.ASGITransport(app=app))`; storages and clients — fakes through `app.dependency_overrides`; JWT — real, signed with a key the tests generate (`tests/support.py`). Checked: status codes, the error body, permissions per route, the OpenAPI schema ↔ routes.
- pytest-asyncio 1.x: `asyncio_mode = "auto"`, `asyncio_default_fixture_loop_scope` and `asyncio_default_test_loop_scope` set in `[tool.pytest.ini_options]`. A session-scoped async fixture (engine, container) — `@pytest_asyncio.fixture(scope="session", loop_scope="session")`, its tests — in the same loop scope. No `event_loop` fixture (removed in 1.0).
- A test engine — `poolclass=NullPool` when tests share a loop scope with other engines.
