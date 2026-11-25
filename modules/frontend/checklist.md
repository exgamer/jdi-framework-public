# Direction frontend checklist

One-line hard rules of any web client (SPA, SSR, micro-frontend), not outside a browser. Layer — after checklist `software` (modules, boundaries, dependencies inward), before the stack. How to read it and marks **E**/**W**/**I** — `core/checklist.md`, intro. Details and forms — slot `architecture` (`web-layers`, `web-data`, `web-state`) and slot `patterns` (`web-*`); security measures — `security.md`.

## Architecture and state

- <a id="feature-modules"></a>**E** Code is organized by features (Feature-Sliced Design or feature modules): imports go only down the layers, a slice is used via its public API (`index`), slices of one layer do not import each other, shared UI kit — no business logic; layer of new code — by sign (`domain-module-cross-import` — `software`); folders the framework fixes (e.g. Nuxt `components/`, `pages/`) — allowed, features grouped inside them. — `architecture/layers.md#framework-folders`
- <a id="dumb-components"></a>**E** A presentational component has no business rules or requests: data and actions come via props or the feature's hook/store; a subject-area rule — in the feature model, not in markup (`business-logic-in-component`). — `architecture/layers.md`, «Component kinds»
- <a id="api-client"></a>**E** Every HTTP request — via the project's one API client (slot `patterns` (`code-client`), `#api-client`, `#auth-refresh`; on the web also CSRF); a direct `fetch` past it or a second 401 handler — `api-client-bypassed`; an endpoint, field or env variable not in the API contract — a question, not a guess. — `architecture/data.md#api-client`
- <a id="server-state"></a>**W** Server state — in a query layer with a cache (keys with every parameter, invalidation after a change), not a copy in the client store; the client store — only UI state (`server-state-in-client-store`). — `architecture/data.md#server-state`
- <a id="response-race"></a>**E** A stale response does not overwrite a new one: the request is cancelled (`AbortController`) or matched to the current key; a change trigger is locked while its request runs — a repeated click or Enter does not send twice (`response-race`). — `architecture/data.md#race`, `patterns/forms.md#lock`
- <a id="narrow-state"></a>**W** State — in the narrowest place: component → URL → subtree context → page → global store only when 2+ unrelated routes or widgets use it; derived values are computed, not stored as a copy; store state is serializable (`state-too-wide`). — `architecture/state.md#ladder`
- <a id="session-reset"></a>**E** Logout, user switch and a forced logout clear user data (slot `patterns` (`code-client`), `#session-reset`): stores, query cache, persisted state, realtime channels (`state-not-reset-on-logout`). — `architecture/state.md#reset`
- <a id="cleanup"></a>**E** Subscriptions, timers, listeners, observers and open connections are released on unmount (`subscription-leak`).
- <a id="web-types"></a>**W** Strict typing (`strict`), no `any` or suppressions; API data — a type or schema at the boundary, not "as received" (`type-safety-off`).

## Screens, forms, lists

- <a id="ui-states"></a>**W** Every screen with data has loading, empty (with and without filters), error with retry, no-permission states; a request error is visible to the user, not only in the console (`missing-ui-states`). — `patterns/errors.md#states`
- <a id="matches-mockup"></a>**W** A screen of the task matches its approved mockup (`docs/tasks/<key>/design/`, when the task has one): states, copy, tokens, components; a deviation — a question, not a choice (`mockup-deviation`). — `patterns/design-system.md#mockup`
- <a id="web-errors"></a>**W** `try/catch` only where the screen keeps working; a fatal error — to the error boundary or global error page; a caught error — to the error tracker, the user — a localized message, not raw server text (`error-not-reported`, `error-swallowed-silently` — core). — `patterns/errors.md#where`
- <a id="field-errors"></a>**E** Server validation errors are shown at their fields, not only in a toast and not by a redirect; they are reset at the start of a new submit (`validation-errors-not-on-fields`). — `patterns/forms.md#field-errors`
- <a id="form-reset"></a>**E** An edit form opened for another record reloads it and resets values and errors (`stale-form-state`). — `patterns/forms.md#reset`
- <a id="after-change"></a>**W** After a change — visible result and the affected queries invalidated or updated, not a page reload; an optimistic update — with rollback on error (`stale-after-mutation`). — `architecture/data.md#query-keys`, `patterns/optimistic.md`
- <a id="url-state"></a>**W** State that must survive reload or be shared (filters, sorting, page, selected item) — in the URL; URL params are parsed and validated before use (`route-param-unparsed`). — `patterns/lists.md#url`, `patterns/routing.md#params`
- <a id="route-guard"></a>**W** A route guard denies a route without a permission rule (public routes — an explicit list), waits for permissions before its first check, shows the 403 screen on denial; the server decides access anyway (`route-guard-fail-open`, `client-only-authorization` — `security.md`). — `patterns/routing.md#guards`
- <a id="list-key"></a>**W** A list item key — a stable id, not the array index (`unstable-list-key`). — `patterns/lists.md#render`
- <a id="by-mockup"></a>**W** A screen — per the mockup (Figma, screenshot); before a new component — search for the existing one (by text, i18n key, look); deviation — only by the user's decision; a user's UI requirement — into project rules («Project rules» of `AGENTS.md`) and for all screens, not one. — `patterns/design-system.md#mockup`
- <a id="design-tokens"></a>**W** Colors, spacing, typography, breakpoints — semantic design tokens, not raw values; a mockup value without a token — a question; each used class, token and icon checked to exist; viewport logic — one project mechanism, not `window.innerWidth` in components (`design-token-bypassed`). — `patterns/design-system.md#tokens`
- <a id="ui-once"></a>**W** The same UI mechanism (table, modal, form with errors) — one component, not a copy per screen; repeating scenarios across features is allowed (O-25) (`ui-mechanism-duplicated`).
- <a id="analytics-once"></a>**W** Analytics events — via one project module with named events; no direct vendor calls in components, no personal data in events (`analytics-direct-call`).

## Accessibility, locales, performance, SEO

- <a id="web-a11y"></a>**E** Accessibility per WCAG: semantic elements (button — `button`, link — `a`), everything interactive works from the keyboard with a visible focus, a modal traps and returns focus, a field and an icon button have an accessible name, contrast at least AA, `aria-*` — only where no native element exists (`a11y-violation`). — `patterns/a11y.md`
- <a id="web-i18n"></a>**E** UI strings — translation keys, a new key — in all project locales (a one-language product with no second locale in the requirements — literals allowed); dates, numbers, currencies, plurals — via the locale formatter (slot `patterns` (`code-client`), `#i18n`); links — via the locale-aware route helper, no hardcoded locale prefix (`i18n-missing-locale`).
- <a id="web-vitals"></a>**W** Performance: Core Web Vitals (LCP, INP, CLS) no worse than before; routes and heavy parts — code splitting; images — with dimensions, a modern format and lazy loading; a long list — paginated or virtualized; a new dependency — with a reason (size, maintenance, license) (`web-performance-budget`). — `patterns/performance.md`
- <a id="ssr"></a>**E** SSR and hydration (if any): server and client markup match — time, randomness, browser APIs (`window`, `localStorage`) — only on the client; page data — via the framework mechanism with a stable unique key, not a repeated request on the client (`hydration-mismatch`); no mutable module-level state on the server (`ssr-shared-state` — `security.md`).
- <a id="seo"></a>**W** A public indexed page: title, description, canonical, one `h1`; a route switched to client-only rendering — `noindex` and out of the sitemap; an app behind login — `noindex` (`seo-missing`). — `patterns/seo.md`

## Security

- <a id="client-security"></a>**E** No secrets in the bundle and public config; session token — in an httpOnly cookie, a token in the URL — removed after use; HTML from data — only after sanitization, no `eval` on data; cookie-based state changes — with CSRF protection; `message` listeners check the origin; CSP and `frame-ancestors` are set; permission checks in the UI are only a convenience, the server decides; a new third-party script or package — on the user's decision. — `security.md`

## Tests and "done"

- <a id="realtime-merge"></a>**W** A realtime event of the user's own change — deduplicated by request id, origin tab or version: not applied again, no second refetch after the mutation's refresh (`realtime-own-change-reapplied`). — `patterns/realtime.md#merge`
- <a id="web-tests"></a>**W** Feature logic — unit tests, a component with behavior — a component test (queried by role and name, network mocked), a key scenario — e2e (slot `test.ui`); in a project without tests "done" — linter, type check, build and browser. — `patterns/testing.md`
- <a id="web-done"></a>**W** "Done" — per `done.md`: browsers, screen sizes, locales, roles and states verified; slot `ui.look` filled — its run on the task's screens; without a browser or a run — "not visually verified" in the result (`ui-not-verified`).
