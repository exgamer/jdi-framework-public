# Direction frontend tag catalog

Tags of any web client. Layer — after catalog `software`, before the stack; level rules and shared tags — core catalog (`approaches/process/review-tags.md`); a finding's level lives only in catalogs (O-24). Client security tags — `security.md`, «Security tag catalog».

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `business-logic-in-component` | [ERROR] | A business rule or API request in a presentational component instead of the feature model | `checklist.md#dumb-components` |
| `api-client-bypassed` | [ERROR] | An HTTP request past the project's API client (direct `fetch`/`axios`), or a second 401/403 handler | `checklist.md#api-client` |
| `entity-request-outside-api` | [WARNING] | A feature, widget or page requests an entity's endpoint itself instead of the entity's `api/` (duplicate keys, missed invalidation) | `architecture/layers.md#entity-api` |
| `server-state-in-client-store` | [WARNING] | Server data copied into the client store instead of a query layer with a cache | `checklist.md#server-state` |
| `response-race` | [ERROR] | A stale response overwrites a new one: no cancellation or key check; a change sent twice | `checklist.md#response-race` |
| `state-too-wide` | [WARNING] | State wider than needed (global instead of local) or a derived value stored as a copy | `checklist.md#narrow-state` |
| `state-not-reset-on-logout` | [ERROR] | User data in stores, query cache, persisted state or open channels survives logout or a user switch | `checklist.md#session-reset` |
| `subscription-leak` | [ERROR] | A subscription, timer, listener or connection not released on unmount | `checklist.md#cleanup` |
| `missing-ui-states` | [WARNING] | No loading, empty, error (with retry) or "no permission" state; a request error only in the console | `checklist.md#ui-states` |
| `mockup-deviation` | [WARNING] | A screen differs from the task's approved mockup (a state, copy, token or component) without a recorded decision | `checklist.md#matches-mockup` |
| `validation-errors-not-on-fields` | [ERROR] | Server validation errors only in a toast or cause a redirect; old errors not reset on a new submit | `checklist.md#field-errors` |
| `stale-form-state` | [ERROR] | An edit form opened for another record keeps the previous record's values or errors | `checklist.md#form-reset` |
| `stale-after-mutation` | [WARNING] | After a change the screen shows old data (no invalidation), reloads the page, or an optimistic change has no rollback | `checklist.md#after-change` |
| `mutation-awaits-refetch` | [INFO] | A mutation awaits the refetch of invalidated queries before it settles: the control stays locked and the error shows later than the response; not when the wait keeps the data from flashing (TanStack Query advises `return invalidateQueries` in `onSettled`) | `patterns/optimistic.md#flow` |
| `route-param-unparsed` | [WARNING] | A route or query param used as a number or enum without parsing and validation; shareable view state not in the URL | `checklist.md#url-state` |
| `route-guard-fail-open` | [WARNING] | A route without a permission rule opens by default; the guard checks before permissions load; a denial is a silent redirect instead of the 403 screen | `checklist.md#route-guard` |
| `unstable-list-key` | [WARNING] | A list item key is the array index or unstable for a list that reorders, filters or deletes | `checklist.md#list-key` |
| `type-safety-off` | [WARNING] | `any`, suppressed type checks, API data without a type or schema | `checklist.md#web-types` |
| `design-token-bypassed` | [WARNING] | A raw color, size or breakpoint instead of a design token; a class, token or icon that does not exist; `window.innerWidth` in a component | `checklist.md#design-tokens` |
| `ui-mechanism-duplicated` | [WARNING] | The same UI mechanism copied across screens instead of one component | `checklist.md#ui-once` |
| `analytics-direct-call` | [WARNING] | A vendor analytics call in a component instead of the project's analytics module; personal data in an event | `checklist.md#analytics-once` |
| `a11y-violation` | [ERROR] | WCAG violation: interactive element without keyboard or focus, no accessible name, non-semantic element, contrast below AA, a modal without focus management | `checklist.md#web-a11y` |
| `i18n-missing-locale` | [ERROR] | A UI string as a literal (a product with two or more locales) or a translation key missing in some locales; a date or number without the locale formatter; a hardcoded locale prefix in a link | `checklist.md#web-i18n` |
| `web-performance-budget` | [WARNING] | Core Web Vitals degraded: heavy code without splitting, an image without dimensions or lazy loading, a long list without pages or virtualization, a heavy dependency without a reason | `checklist.md#web-vitals` |
| `hydration-mismatch` | [ERROR] | SSR and client markup diverge: time, randomness, a browser API during server render; page data requested again on the client | `checklist.md#ssr` |
| `realtime-own-change-reapplied` | [WARNING] | The user's own change echoed back by a realtime event is applied again or triggers a second refetch (after the mutation's refresh) | `checklist.md#realtime-merge`, `patterns/realtime.md#merge` |
| `seo-missing` | [WARNING] | A public indexed page without title, description, canonical or `h1`; a client-only route still indexable | `checklist.md#seo` |
| `ui-not-verified` | [WARNING] | "Done" without a browser check per `done.md` (slot `ui.look` filled — no run of it on the current tree: `--last`) and without the mark "not visually verified" | `checklist.md#web-done`, `done.md` |
