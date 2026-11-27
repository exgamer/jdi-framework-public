# Finding tags (FastAPI): supplement to the shared catalog

Tags whose mechanism is in FastAPI, Pydantic, SQLAlchemy or Alembic. Levels, chain catalog order, security — `approaches/process/review-tags.md`, introduction. Report names — `tag-names.json`.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `dependency-commits-after-response` | [ERROR] | A commit after `yield` in a dependency with the default scope — it runs after the response is sent; a failed commit follows a sent 200 | `conventions.md#uow` |
| `orm-implicit-io` | [ERROR] | `async_sessionmaker` without `expire_on_commit=False`, a relationship without `lazy="raise"` read without `selectinload`/`joinedload` — implicit I/O in async code (`MissingGreenlet`, N+1) | `conventions.md#session` |
| `patch-unsent-vs-null-mixed` | [ERROR] | PATCH does not tell «not sent» from `null`: `is not None`, `exclude_none=True` instead of `model_fields_set` | `conventions.md#patch` |
| `route-response-model-missing` | [WARNING] | A route without a response schema (return annotation or `response_model`) — an ORM model, an entity or a `dict` goes out as is | `conventions.md#response-model` |
| `error-body-not-contract` | [WARNING] | An error body other than `{"error": {"code", "message", "fields"}}`: FastAPI's default `{"detail": ...}`, a handler outside the one table | `conventions.md#error-body` |
| `fastapi-route-form` | [WARNING] | A dependency as `= Depends(...)` default instead of an `Annotated` alias; `response_model` repeating the return annotation | `conventions.md#depends-edge` |
| `http-client-per-call` | [WARNING] | An `httpx` client created per call instead of one shared client per upstream from the lifespan | `conventions.md#http-client` |
