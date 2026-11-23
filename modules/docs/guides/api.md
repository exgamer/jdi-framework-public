# API documentation

Reference for an HTTP API (REST, JSON over HTTP); the same parts apply to gRPC, GraphQL and events. The rule — `checklist.md#api`; template — `results/api.md`.

---

## <a id="source"></a>One source

- The contract (OpenAPI 3.1, AsyncAPI 3 for events, `.proto`, GraphQL schema) is the source. The reference page is generated from it or links to it. Why: a hand-written copy of fields drifts from the code on the next change.
- Descriptions live in the contract: `summary`, `description`, field `description`, `example`. A gap in the page is fixed in the contract, not in the page.
- The contract is in the repository and changes in the same MR as the code. A test or linter (Spectral, `buf lint`) checks it on every MR.
- Examples in the contract are tested: validated against the schema in CI, and run against a test server where possible (contract tests, Schemathesis, Dredd). Why: an example that fails validation teaches a wrong request.
- A guide ("Paginate results", "Handle webhooks") — a separate how-to that links to the operations.
- SDKs in several languages — a snippet per language for each guide step, generated or tested like code; the same steps in each.

## <a id="operation"></a>Every operation

- `summary` — a verb phrase: "Create an order". `description` — what it does, side effects (sends an e-mail, charges a card), idempotency.
- Auth: the scheme (bearer token, OAuth 2 scope, API key) and the permission or role it needs.
- Parameters and body fields: type, required, format (`date-time`, `uuid`), limits (`minLength`, `maximum`, `enum`), default, units. A field the reader cannot guess — a description, not only a name.
- A request example and a response example for the success case, with realistic but fake values (`checklist.md#secrets`).
- Every error the client can handle: status, error code, when it happens, what to do. Not only `500`.
- Paging, sorting, filters: the parameters, the limits, the order guarantee.
- Rate limits and timeouts: the numbers and the headers that report them.

## <a id="errors"></a>Errors

- One error format for the whole API, for example RFC 9457 Problem Details: `type`, `title`, `status`, `detail`, field errors.
- A table of error codes: code, HTTP status, meaning, client action ("retry with backoff", "fix field X", "do not retry").
- Say which errors are safe to retry and how: backoff, idempotency key.

## <a id="auth"></a>Authentication guide

- A separate how-to: how to get credentials, the token lifetime, how to refresh, how to revoke.
- A working request with a placeholder token: `Authorization: Bearer <API_TOKEN>`.
- Scopes or permissions table: scope → operations.
- Never a real token, key or a user's data in an example.

## <a id="versioning"></a>Versioning and changes

- The versioning scheme is stated once: in the path (`/v1/`), a header or a media type; what counts as a breaking change.
- Breaking: a removed or renamed field, a new required field, a changed type, meaning or default, a removed value of an enum in a response, stricter validation. A breaking change — a new version, not an edit of the current one.
- Additive (a new optional field, a new operation) — the same version. Clients ignore unknown fields: say so in the guide.
- Deprecation: mark the item (`deprecated: true`), name the replacement and the removal date; send the `Deprecation` and `Sunset` headers if the API uses them.
- A deprecation policy is published once: the minimum notice period and how clients learn about it.
- An API changelog: every change with the date and the version, breaking ones marked (slot `docs.guides` (`doc-changelog`)).

## <a id="events"></a>Events and webhooks

- Every event: name, when it is sent, the payload schema with an example, the delivery guarantee (at least once), the order guarantee.
- Webhooks: how to check the signature, retry policy, how to reply, how to replay a missed event.
