# Module fastapi: the FastAPI framework

Framework rules for a FastAPI service: Pydantic v2 schemas, SQLAlchemy 2 async with a Unit of Work, Alembic, PostgreSQL. Stands on `python` (`requires`; `../python/README.md`). A role reads `layers` slots (checklist, conventions, tags, security, structure) down the chain `software` → `backend` → `python` → `fastapi`; on conflict the more specific module wins. Enabled by `pyproject.toml` with `fastapi`.

| File | Contents |
|---|---|
| `checklist.md` | framework **checklist**: hard rules one line each with anchors |
| `structure.md` | layers and imports (`#layers`), file per role (`#layer-contents`), the `src/<package>/` tree and paths (`#paths`), new module (`#new-module`), tests: unit with fakes, integration on Postgres with a savepoint rollback, API through `ASGITransport` (`#tests`) |
| `conventions.md` | thin route, `Depends` at the edge, authentication on the router, response model, one error body, schemas and PATCH, pagination, session and Unit of Work, side effects after commit, one statement per repository method, conditional transitions, unique violation → 422, shared HTTP client, settings, health, Alembic |
| `security.md` | vulnerability signs in FastAPI code (`text()`, `model_dump()` into a model, router without authentication, PyJWT without `algorithms`, CORS, docs in prod, proxy headers, uploads), measures by layer, the audit perimeter |
| `review-tags.md`, `tag-names.json` | finding tags whose mechanism is in FastAPI, Pydantic, SQLAlchemy, Alembic, with level; their report names |
| `review-checks.md` | what to decide on analyzer candidates, routes and permissions, data under a behavior change, Alembic revisions |
| `guard.json` | stop: `alembic upgrade`/`downgrade`/`stamp` — on «yes» |
| `map.py` | part of the project map (slot `map.build`): units, layout, routes with full prefixes and `auth`, tables from ORM models and `op.create_table`, settings env names, outbound `httpx` calls, class fields |
| `lint/` | profile `fastapi` of the Python engine (`lint/profile.py`): ruff `FAST`, banned `requests` and python-jose, B008 allowed calls, `pydantic.mypy`, Alembic revisions out of the run, layer contracts by import-linter (config built from `structure.md#layers`); line rules `lint/greps.json`; rule table `lint/RULES.md` |
| `examples/tariff/` | **reference example**: the tariff slice with every layer (`examples/tariff/README.md`); stand — `py-check/` ([README](py-check/README.md)) |
