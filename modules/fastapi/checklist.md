# FastAPI checklist

Hard FastAPI, Pydantic, SQLAlchemy and Alembic rules, one line each. How to read and marks **E**/**W**/**I** — `core/checklist.md`, introduction. Language items — `../python/checklist.md`. «By program» — `tools/lint/lint.py python` with profile `fastapi` catches it (`lint/RULES.md`).

## Layers and edge

1. <a id="layers"></a>**E** Imports follow `structure.md#layers`: domain and workflow import no FastAPI, Starlette, SQLAlchemy, httpx, Pydantic; contexts, sibling modules and workflows import each other not (`layer-dependency-forbidden`, `domain-cross-domain-access`, `domain-module-cross-import`, `workflow-calls-workflow`, by program). — backend [#layers](../backend/checklist.md#layers); `structure.md#layers`
2. <a id="thin-router"></a>**E** A route: schema → mapper → one service or workflow call → response schema; no session, query or business branch (`controller-has-logic`). — backend [#thin-entry](../backend/checklist.md#thin-entry); `conventions.md#thin-router`
3. <a id="depends-edge"></a>**W** `Depends` only in `entrypoints/`, as an `Annotated` alias; inner classes get collaborators in `__init__` from the composition root (`fastapi-route-form`, by program in part). — `conventions.md#depends-edge`
4. <a id="auth-router"></a>**E** Authentication — a dependency of the audience router `entrypoints/<audience>/http/router.py`; permission — a dependency per route (`missing-auth-middleware`). — backend [#auth-route](../backend/checklist.md#auth-route); `conventions.md#auth-router`
5. <a id="response-model"></a>**W** Every route returns a `Read` schema by its return annotation or `response_model` (`route-response-model-missing`). — `conventions.md#response-model`
6. <a id="error-body"></a>**W** Every error, validation errors too — `{"error": {"code", "message", "fields"}}` from one handler table (`error-body-not-contract`). — `conventions.md#error-body`

## Schemas

7. <a id="schemas"></a>**E** Separate `Create`/`Update`/`Read` schemas; a request schema — `extra="forbid"`, bounds on every field; no `Model(**schema.model_dump())` into an ORM model or an entity (`request-body-not-strict`, `request-missing-bounds`, `mass-assignment`). — backend [#input-format](../backend/checklist.md#input-format); `conventions.md#schemas`
8. <a id="patch"></a>**E** PATCH reads `model_fields_set`: «not sent» ≠ `null` (`patch-unsent-vs-null-mixed`). — backend [#put-full](../backend/checklist.md#put-full); `conventions.md#patch`
9. <a id="pagination"></a>**E** `page` 1–10000, `per_page` 1–100 by `Query` bounds; list body `{"data", "meta"}` (`list-params-contract`). — `conventions.md#pagination`

## Session and queries

10. <a id="session"></a>**E** `async_sessionmaker(..., expire_on_commit=False)`; relationships `lazy="raise"`, loaded by `selectinload`/`joinedload` (`orm-implicit-io`, by program in part). — `conventions.md#session`
11. <a id="uow"></a>**E** The Unit of Work owns the session, the use case commits; no commit after `yield` in a dependency with the default scope (`dependency-commits-after-response`, a candidate by program). — `conventions.md#uow`
12. <a id="after-commit"></a>**E** No HTTP call or publish inside an open UoW, a read one too; delivery with the write — an outbox row (`service-side-effect-timing-wrong`, `side-effect-without-outbox`). — backend [#tx-no-side-effects](../backend/checklist.md#tx-no-side-effects); `conventions.md#after-commit`
13. <a id="one-query"></a>**E** A repository method — one statement (a paginated list — count and page); an update — one `update().where()`, not get → change → flush (`repository-multi-query`). — backend [#repo-one-query](../backend/checklist.md#repo-one-query); `conventions.md#one-query`
14. <a id="query-whole"></a>**W** A `select()` built whole in its method, no `Select` helpers or column constants, no `session.query()` (`query-split-into-pieces`). — backend [#repo-query-visible](../backend/checklist.md#repo-query-visible); `conventions.md#query-whole`
15. <a id="transition"></a>**E** A transition — `update().where(status == expected)`; no row — the repository raises the module's state-changed error → 422 (`race-on-status`). — backend [#state-transitions](../backend/checklist.md#state-transitions); `conventions.md#transition`
16. <a id="unique"></a>**E** `IntegrityError` of a named unique constraint → 422 with the field by a constraint → field map (`race-on-uniqueness`). — backend [#concurrency](../backend/checklist.md#concurrency); `conventions.md#unique`

## Clients, settings, migrations

17. <a id="http-client"></a>**W** One `httpx.AsyncClient` per upstream from the lifespan, with a timeout; no client per call (`http-client-per-call`, a candidate by program). — `conventions.md#http-client`
18. <a id="settings"></a>**E** Settings — one `BaseSettings`, required fields without defaults, secrets `SecretStr` (`config-missing-validation`). — `conventions.md#settings`
19. <a id="alembic"></a>**E** Alembic runs by a separate command, never from the lifespan or `create_all()`; one change per revision, the first revision of a context — its tables together (`migration-run-at-startup`, by program). — `conventions.md#alembic`
20. <a id="db-actions"></a>**E** `alembic upgrade`/`downgrade`/`stamp` on a shared DB — only on «yes». — core [#db-actions](../../core/checklist.md#db-actions)
