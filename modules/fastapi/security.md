# Security (FastAPI): signs in code

FastAPI, Starlette, Pydantic, SQLAlchemy and PyJWT calls that violate or close a measure. Catalog, measures, levels, how to read — `approaches/process/security.md`, "Security tag catalog"; language signs — `../python/security.md`. «By program» — a rule of `lint/RULES.md`.

<a id="signs"></a>
## Signs in code

| Tag | Violates | Closes | Measure |
|---|---|---|---|
| <a id="sql-injection"></a>`sql-injection` | `text(f"…")`, `text("…" % x)`, `text("…".format(x))` (a candidate by program); `.order_by(text(sort))` or `literal_column(name)` with a name from the request | bound parameters (`text("… where id = :id")` with values); a sort column — a map from the allowed names to columns | `#injection` |
| <a id="mass-assignment"></a>`mass-assignment` | `Model(**schema.model_dump())`, `entity.__dict__.update(...)`, `setattr` over the schema's fields into an ORM model or an entity (a candidate by program); a request schema without `extra="forbid"` | a field-by-field mapper into a domain command; state fields — only through a transition (`conventions.md#schemas`) | `#write-from-request` |
| <a id="missing-auth-middleware"></a>`missing-auth-middleware` | a router of an audience without an authentication dependency; a route added to an `APIRouter` without `dependencies=[Depends(...)]` where the sibling routes have one; a router included into the app outside its audience router | authentication on the audience router (`conventions.md#auth-router`); a public route — deliberate, with the reason in the MR | `#auth` |
| <a id="fail-open-authorization"></a>`fail-open-authorization` | a permission dependency that returns without raising when the permission is unknown or the claim is missing | an unknown permission or a missing claim — 403 | `#auth` |
| <a id="jwt-validation-weak"></a>`jwt-validation-weak` | `jwt.decode(token, key)` without `algorithms=[...]`; `options={"verify_signature": False}` or `verify_exp`, `verify_aud`, `verify_iss` off (by program); `audience`/`issuer` not passed when the issuer sets them; python-jose (banned by program) | PyJWT: `jwt.decode(token, key, algorithms=["RS256"], audience=..., issuer=...)`; the key by `kid` from the issuer's JWKS (`PyJWKClient`) | `#auth` |
| <a id="cors-misconfigured"></a>`cors-misconfigured` | `CORSMiddleware(allow_origins=["*"], allow_credentials=True)` — Starlette then echoes any `Origin` with credentials (by program); `allow_origin_regex` that matches foreign hosts | the origin list from the settings; no browser access across origins — no `CORSMiddleware` | `#leaks` |
| <a id="internal-details-leak"></a>`internal-details-leak` | a route without a response model returns an ORM model, an entity or a `dict` with extra fields; an error handler returns `str(exc)`, a trace or SQL; `FastAPI(debug=True)` outside local | a `Read` schema as the return annotation (`conventions.md#response-model`); one error body (`conventions.md#error-body`) | `#leaks` |
| <a id="api-docs-exposed"></a>`api-docs-exposed` | `/docs`, `/redoc`, `/openapi.json` on in prod without authentication | `FastAPI(docs_url=None, redoc_url=None, openapi_url=None)` unless a setting that is off by default turns them on | `#api-docs` |
| <a id="spoofable-rate-limit"></a>`spoofable-rate-limit` | a limit or a log by `request.client.host` with uvicorn `--forwarded-allow-ips="*"` or `ProxyHeadersMiddleware(trusted_hosts="*")` — any client sets `X-Forwarded-For` | trusted proxies — the own proxy addresses only | `#brute-force` |
| <a id="insecure-file-upload"></a>`insecure-file-upload` | `UploadFile.filename` in the stored path; type from `UploadFile.content_type` (client-declared); `await file.read()` of an unbounded file | a generated name; type by content against an allowlist; a size limit read in chunks | `#files` |
| <a id="missing-server-timeouts"></a>`missing-server-timeouts` | uvicorn without `--timeout-keep-alive`, no body size limit at the proxy or in a middleware | limits at the proxy; `--limit-concurrency`, `--timeout-keep-alive` set | `#server-limits` |
| <a id="hardcoded-secret"></a>`hardcoded-secret` | a default value of a secret field in `BaseSettings`; a key as a literal | a required `SecretStr` field without a default (`conventions.md#settings`) | `#secrets` |

<a id="layer-measures"></a>
## Measures by layer

Layer table — `../backend/architecture/layers.md`, «Measures by layer». In FastAPI:
- format — the Pydantic request schema and `Path`/`Query` bounds, no I/O in validators (`conventions.md#schemas`);
- role and permission — the router and route dependencies (`conventions.md#auth-router`); the actor and scope — a dependency result passed to the service as a value;
- existence of a related record — the service or workflow through the repository Protocol;
- owner scope — a condition in the repository statement; the scope type has an explicit `all` flag, no `None` meaning «all»;
- uniqueness — a named unique constraint + `IntegrityError` → 422 with the field (`conventions.md#unique`);
- input values without data — `validator.py` of the module; state rules — entity methods (`../backend/architecture/entity.md`).

<a id="audit-scope"></a>
## Audit perimeter

Core `audit` mode (`approaches/process/security-audit.md`), step A. No path given — `src/<package>/` (`entrypoints`, `domains`, `workflows`, `infrastructure`, `bootstrap`) and `migrations/`. Units of distribution between agents — audience routers (`entrypoints/<audience>/http/`) with their contexts, then `domains/<context>/`.
