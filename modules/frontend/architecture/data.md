# Data and API

How a web client talks to the server. Stack form (fetch library, query library) — the stack's slots `structure` and `conventions`. A tag's finding level — `review-tags.md`.

---

## <a id="api-client"></a>One API client

One client, its parts, error normalization, endpoints from the contract, single-flight token refresh — slot `patterns` (`code-client`), `#api-client`, `#auth-refresh`. Web form:

- The client lives in `shared/api` and also sends the CSRF header on state-changing requests; each entity has its methods (`entities/<x>/api`) built on it.
- A direct `fetch`/`axios` call in app code past the client (403 from CSRF, broken auth), or a second 401/403 handler elsewhere — `api-client-bypassed`.
- A response type and a request body type — in the slice's `types`, not inline; a runtime schema (zod, valibot, io-ts) at the boundary when the server is not trusted to keep its contract (`type-safety-off`).

## <a id="server-state"></a>Server state vs client state

| Kind | Where | Example |
|---|---|---|
| **Server state** — a copy of server data | query layer with a cache (TanStack Query, SWR, RTK Query, Apollo, framework data fetching) | issue list, user profile |
| **Client state** — exists only in the browser | the narrowest place (`state.md`) | open panel, draft text, selected rows |
| **URL state** — survives reload and sharing | route params and query | filters, sorting, page, selected issue |

Server data is not copied into a client store (`server-state-in-client-store`): the cache owns it — keys, staleness, retries, refetch on focus and reconnect, invalidation after a change.

## <a id="query-keys"></a>Query keys and invalidation

- A key holds everything the response depends on: `['issues', projectId, {status, assignee, page}]`. A missing parameter — a stale response under the wrong filter.
- After a change — invalidate or update exactly the affected keys (the list and the item), not "refetch everything" and not a page reload (`stale-after-mutation`).
- SSR data — the framework's data mechanism with a **stable unique key** per page and params; a shared key across pages keeps stale data in memory (`hydration-mismatch` for a double request on the client).

## <a id="loading-by-trigger"></a>Loading by trigger

| Trigger | How |
|---|---|
| Page data | route loader / framework data fetching / query hook at the page or widget level |
| User action (click, submit) | a direct call of the entity API in the handler, then cache invalidation |
| Search as you type | debounce 200–400 ms + cancellation of the previous request (`response-race`) |
| Dependent request | starts when its input is ready (`enabled` / guard), not with `undefined` |
| Parallel independent requests | in parallel (`Promise.all` / parallel queries), not one after another |

## <a id="race"></a>Races

- A response for a stale key does not overwrite a new one: the query layer handles it, a manual request — `AbortController` or a "latest request" guard (`response-race`).
- Parallel writes into one variable from several requests — each writes its own slot, or the last one wins by design and it is stated.
- A change request is not sent twice: the trigger is locked while it runs (`patterns/forms.md`).

## <a id="bff"></a>Server routes (BFF)

An own server route of the web app — only when it is needed:
- to hide a secret or a service header from the browser;
- to assemble or reshape data of several services before the client;
- to set httpOnly session cookies.

Not for proxying every call "just in case". External calls from the BFF — via one server-side client, the same error normalization. Secrets — in server-only config, never in public runtime config (`secret-in-client-bundle`).

## <a id="list-in-one-request"></a>Lists in one request

- A list and the data its items show come in one request (the list endpoint returns what the cards need, or one request by a set of ids) — not a request per item in a loop or an async `map` (`external-call-in-loop`; general rule — slot `patterns` (`code-external-calls`), `#batch`). The API returns items only one by one — ask the backend for a batch endpoint; until then — bounded parallelism (a few requests at a time) and the query cache, so an item loads once. A candidate line of the direction's line rules (`lint/greps.json`, `api-call-in-loop`) marks an API call in a loop for review.

## Pagination, filters, real time

- List pagination, filters, sorting — `patterns/lists.md`.
- Optimistic changes and rollback — `patterns/optimistic.md`.
- Live updates (WebSocket, SSE) merged into the cache — `patterns/realtime.md`.
