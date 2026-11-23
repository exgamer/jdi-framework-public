# REST API

API rules of any team. The organization's agreement — exact URL scheme, response wrapper and format, pagination and errors, list defaults, response content — slot `org.api`; without the slot — the form of the project's existing routes and responses.

---

## Documentation

- Every endpoint is documented in OpenAPI/Swagger: input parameters, response structure, all HTTP codes, errors, a short description of the business logic.
- No docs — no review or release. Routes/DTOs changed → swagger regenerated.
- Swagger UI and the schema are not published in prod: the docs route is enabled by an explicit setting and off by default (`approaches/process/security.md`, `design` mode questions); needed in prod — only behind authentication (`api-docs-exposed`, `approaches/process/security.md`).

## Methods

| Method | Purpose |
|---|---|
| GET | resource or collection |
| POST | creation or a domain action that does not fit CRUD |
| PUT | full update |
| PATCH | partial update |
| DELETE | deletion |

PUT gets full valid resource data: every field must be sent (`null` — only if the field can be cleared), a missing field — 422, not `null` in the DB. The service writes it whole.

A URL describes a resource, no verbs. An action outside CRUD — last segment `action` (`sort`, `publish`, `cancel`) with POST.

PATCH and PUT do not change status: the `status` field and other state flags are not accepted in an update body; each transition — its own endpoint `POST …/{id}/<action>` (`archive`, `cancel`, `set-default`), no generic "change status" (O-28, `architecture/entity.md`, «State transition»; tag `status-in-update-request`).

## URL

Path scheme — the organization's agreement (slot `org.api`, «URL scheme»); without the slot — like the project's existing routes.

New code — per the scheme (tag `url-not-by-scheme`). Not under the scheme — service endpoints of context `system` (liveness and readiness, metrics: `/healthcheck/*`, `/metrics`): they are not an API resource (`architecture/service.md`, «Healthcheck»). An existing path not per the scheme — **[WARNING]** "inherited" (`approaches/process/review.md`, «Order», item 3a): a clients' contract, changed only by a new version on the user's answer (section «Versioning»).

- kebab-case; entity — plural (`tariffs`, `categories`), both in the collection path and the record path (`/tariffs/{id}`).
- Version — only in the path, never in the domain (`api-v2.domain.kz` is forbidden).

## Input validation

Format only (O-11, `architecture/layers.md`); entrypoint validation has no storage queries or access checks.

- `id` and `*_id` — positive integer (`> 0`), including `id` in the path (`/{id}`): `id ≤ 0` — **422** in all stacks (Go — translate the path/query parameter parse error into `ValidationException`; PHP — `id > 0` in request validation). An existing 400/404 response to `id ≤ 0` — **[WARNING]** "inherited". Upper bound of `id` — the DB `bigint` limit (`9223372036854775807`): above — 422, not overflow; no smaller arbitrary limit on `id`. Holding bounds so a non-integer yields one error — per stack (PHP — slot `conventions`, `#id-bounds`). An SDK limit below `bigint` (path parameter parsing) is not a finding; the limit itself — per the SDK reference of the project's version (Go — slot `sdk.topics`, topic `entrypoint/http`).
- An external system's key in the path (an operator's station code) — its format (pattern, length), not `id > 0`, which is for own records.
- A list without pagination — only with an explicit upper bound from config (`…_LIST_MAX`) and a reason in `design.md`; above it — truncated with a sign or an error, not unbounded.
- Strings — `max:` (length), numbers and **arrays** — an upper bound (`max:`, `between:`, element limit): an array without a limit — DoS via the request body.
- Allowed values — via enum (`Rule::enum()`, `binding:"oneof=…"`), not a string comparison; a new enum case updates both validation and Swagger (`enum-list-drift`).
- A nested collection — a list of objects (`list` + `{field}.*: array`), not "an array of anything" (the core silently builds an empty collection).
- PUT — full data: every field must be sent (`required` / `present|nullable`), a missing one — 422 (O-10).
- Pagination (tag `list-params-contract`) — `page`: missing or `0` — first page; negative — 422; upper — 10000 (deep OFFSET, `patterns/performance.md`), above — 422. `per_page`: missing — the organization default (slot `org.api`, «List defaults»; without the slot — like existing project lists), bounded (≤ 100, `performance.md`). Sorting — enum of allowed fields.
- `page` = 0 or missing is converted to **1 when parsing the request** — in the Request or entrypoint mapper, before any offset computation; downstream `page` ≥ 1 (`(page − 1) × per_page` on an unsigned type overflows). The Go SDK paginator converts 0 to 1 itself, but other offset computations exist: a list from several stores, cache, external API.
  ```go
  // bad: page 0 goes to the domain, own offset computation overflows
  offset := (search.Page - 1) * search.PerPage
  // good: entrypoint mapper (reference example — `indexRequestToSearch`)
  page := max(request.Page, 1)
  ```
- List sorting — explicit and stable (tag `list-without-default-sort`; tag levels — `approaches/process/review-tags.md`): a list query always ends with an explicit `ORDER BY`; default — key or date + `id`. Client-chosen sorting — an enum parameter of allowed fields, documented in Swagger; allowed fields are listed explicitly. Mechanism — slot `conventions`, `#list-sort`.
- List request field = filter field = condition (tag `request-filter-not-applied`): every list request field goes into the filter (DTO/search parameters) and is applied as a condition in the repository query, and vice versa; a field that is validated but does not filter — remove it (not carried over from legacy "as it was"). Mechanism — slot `conventions`, `#list-filters`.
- Two filters on one column (tag `list-filters-conflict`) — e.g. `status` and the derived `archived` (default "no archived"): an explicitly passed filter wins over the derived default (`?status=archived` without `archived` returns archived ones, not an empty list); an explicitly passed contradictory pair (`status=archived&archived=0`) — **422**, checked at input validation (the request validation of the list endpoint), not in the service or the repository. The combination rule — in the Swagger parameter descriptions; the derived filter default — as text in the parameter description, no `default` in the OpenAPI schema (a client filling in schema defaults would send the contradictory pair itself).
- A value applied later to traffic (IP/CIDR list, URL, limit, template) is validated on write — 422, not a failure on application: URL — with a scheme, limit `0` with the restriction enabled — an error, string-compared values — normalized to one form (case, IPv6 notation) (`stored-value-not-validated`).
- Format normalization (phone, number) — at the boundary by calling a helper, downstream — the already normalized value (`core/style.md`, «Repeated handling — one helper»).

## Statuses

200 success · 201 created · 204 no content · 400 bad request (body cannot be parsed) · 401 unauthorized · 403 forbidden · 404 not found · 405 method not allowed · 409 version conflict · 413 body over limit · 415 unsupported `Content-Type` · 422 validation and business rule · 429 rate limit exceeded · 500 server error · 502 external service returned an error · 503 service or external service unavailable (incl. readiness) · 504 external service did not answer in time.

<a id="http-semantics"></a>
### HTTP semantics

Status and method are part of the contract (client retries, proxy routing, monitoring rely on them). Violation — `http-status-misused` (levels — tag catalog).

- **Status reflects the result.** An error is not 2xx with a flag or error code in the body; success is not 4xx/5xx.
- **A client error is 4xx, not 5xx.** Unparseable body — 400, wrong field type or format — 422, no resource — 404, body over limit — 413: input parsing never leads to a panic and 500. 500 — only an unexpected failure of the service itself.
- **Method safety and idempotency.** GET does not change state (no write, no side action). PUT and DELETE are idempotent: repeating the same request changes nothing beyond the first. POST is not idempotent — where a client or broker repeats it, an idempotency key is needed (`missing-idempotency`, `../patterns/idempotency.md`).
- **Codes by meaning.** Creation — 201 with the created resource; 204 — only without a body. 401 — no or invalid authentication; 403 — authenticated, no permission for the operation. A record by id outside the actor's scope — 404, not 403 (does not reveal a foreign record exists); a scope owner id in the request — 403, a foreign related record id in input — 422 (`architecture/layers.md`, «Record ownership by scope — two cases»; `../checklist.md#cross-scope-input`). Method not supported by the route — 405 with an `Allow` header, not 404. Rate limit exceeded — 429 with `Retry-After`.
- **422 and 409.** A business rule violation and a conflict with the current state (repeated archiving, duplicate unique field — unique index and catching the violation, cannot delete something in use) — 422 (released codes are the clients' contract; changing one is a breaking change). 409 — only a version conflict on concurrent editing (record version or `If-Match` mismatch).
- **External service failure is not 500.** The external service returned an error or an unparseable response — 502; did not answer in time — 504; unavailable (connection refused, circuit breaker open) — 503. The external service client returns a typed error (sentinel or type in infrastructure), the entrypoint chooses the code; mapping in the stack — slot `sdk.topics`, errors topic (without SDK — the shared response component, `core/style.md`, «Technical mechanics — as a component»).
- **Response body** — `application/json` (UTF-8), including errors: the API response format (section «Response format»), not HTML or the framework's default text (router 404/405, panic).

Codes an endpoint may return (including from route and group middleware: 400/413/415 for the body, 401/403) — in its Swagger (tag `swagger-status-mismatch`, both stacks; an endpoint with no Swagger at all — PHP `controller-missing-swagger`).

## Response format

Uniform for all responses. The wrapper comes from SDK middleware (Go SDK — `FormattedResponseMiddleware` + `response.*`, a PHP SDK — its response middleware on the route), without SDK — own response component (`core/style.md`, «Technical mechanics — as a component»); it is not built in the controller and Response classes (`response-double-wrap`); it is still described in Swagger (the actual format).

- Wrapper, pagination format and errors — the organization's agreement (slot `org.api`, «Response format»); without the slot — like the project's existing responses. A pagination block not in this format — tag `pagination-format`.
- Error — the actual SDK/core response format (described in Swagger as is). `file` and `trace` — only in debug mode (PHP `app.debug = true`); debug is off on environments.
- Response content (which related data is returned and how the client chooses it) — slot `org.api`, «Response content»; without the slot — like the project's existing endpoints.

## Versioning

- A new version — only on a breaking change: request/response format changed, fields removed/renamed, old clients break. Breaking without a version — only on the user's answer "break with approval" (`approaches/process/impact-analysis.md`, «Backward compatibility», O-29).
- Does not change: a new response field, an optional parameter, a new endpoint, internal implementation, performance, logic without a contract change.
- The business process itself changed → a new endpoint with a different resource name, not a new version of the old one.
- Refactor, rewrite, migration: keep the contract or follow the rules — always a question to the user; following the rules — via a new version, the old one unchanged until removed by a separate task; no flags (`approaches/process/legacy-refactor.md`, «Contract: keep or follow the rules», O-19).
