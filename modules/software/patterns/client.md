# Client apps

Any app with screens that talks to its backend — web client, mobile app, desktop. Platform forms (library names, storage, gestures, keyboard) and the tags — the client direction: web — slot `architecture` (`web-data`, `web-state`) and slot `patterns` (`web-*`); mobile — slot `architecture` (`mobile-data`, `mobile-layers`, `mobile-lifecycle`) and slot `patterns` (`mobile-*`). A finding's level with a tag — in the tag catalog (slot `review.tags`).

---

## <a id="api-client"></a>One API client

- All HTTP to the backend goes through **one project API client**: base URL per environment, auth, locale, request id (`logging.md#request-id`), timeouts, cancellation and retries (`external-calls.md#timeouts`, `#retries`), error normalization. Each feature's API methods are built on it.
- A direct call past the client, or a second 401/403 handler elsewhere, loses these parts — the direction's tag. Exception — the client's own login and refresh calls, where there is no token yet.
- The server error format is normalized once in the client (`{code, message, fields}`) into typed kinds: no network, timeout, unauthorized, forbidden, validation, server, unknown. Screens do not parse raw responses.
- Endpoints, fields, query parameters, enums and settings come from the API contract (OpenAPI, backend code, `design.md`). Not there — a question to the user or the backend, not a guess (`core/principles.md`, «Gaps and disputes»).

## <a id="auth-refresh"></a>Token refresh — single-flight

- On 401 the client runs **one** refresh at a time; parallel requests wait for it, then repeat with the new token. Why: N refreshes rotate the refresh token N times and break the session.
- Refresh fails (401, invalid grant) — session end: `#session-reset`, then login. A network error during refresh keeps the session and shows "no network".
- 403 and "session expired" — one handler in the client.

## <a id="screen-states"></a>Screen states and errors the user sees

- A screen with data has the states: loading (first load — the layout's skeleton), content, empty (with and without filters), error with retry, no permission; a screen that can show cached data offline — also "no network". A refresh with data on screen keeps the data and shows a non-blocking indicator. Missing states — the direction's tag.
- An error is shown as a localized message by its kind (translation key), not raw server text, an exception message or a stack trace; details for support — the request id (`errors.md#boundaries`).
- A caught error that is not re-thrown goes to the error tracker with context (screen or route, action, request id), not only to the console (`core/style.md`, «Errors», `#error-reported`). Tokens, request bodies, personal data — never in the console, the tracker or analytics (`approaches/process/security.md#logs`).

## <a id="state"></a>Where state lives

- State lives in the narrowest scope that needs it; a global store — only for state that two or more unrelated screens read or change.
- A value derived from others is computed, not stored as a second copy kept in sync.
- Server data has one owner — the query cache or the local DB; a screen or a client store does not keep its own copy.

## <a id="session-reset"></a>Session reset

- Logout, a user switch and a forced logout (refresh failed, account blocked) clear everything user-bound: tokens, in-memory stores and user-scope objects, caches (query, HTTP, images of private content), persisted state and the user's local data, queued changes, open realtime channels, the user's scheduled jobs, the analytics and error tracker user id; device bindings (push token) are released on the server. Why: the next user on the same device sees the previous one's data. Platform list and tag — the direction's.

## <a id="offline-queue"></a>Offline changes

- Offline behavior is decided in the design per screen: read-only cache, edits queued, or online only with a clear "no network" state. A change is never silently lost: disabled with a hint, or queued.
- A queued change is persisted (survives a restart): operation, payload, idempotency key generated once and kept across retries, attempt count, created time. Operations on one entity are sent in order; independent ones may go in parallel.
- The UI shows pending items and failed ones with retry or discard. A permanent error (validation, 403) stops the item and shows it to the user; a temporary one (network, 5xx) is retried with backoff (`external-calls.md#retries`).
- Temporary local ids are mapped to server ids after the create succeeds; queued operations that reference a local id get the server id.

## <a id="i18n"></a>Locales

- UI text — translation keys in localization resources, never a literal in code; a web product with one locale and no second in the requirements — literals allowed (a mobile app — resources always, the platform's way). A new key goes into every project locale in the same change; a missing translation — a question or a marked placeholder, not a silent fallback that ships.
- Plurals — through the plural mechanism (ICU `{count, plural, …}` or the platform's): many languages have more than two forms. Full sentences with placeholders, not concatenation. A key names the meaning (`order_cancel_confirm_title`), not the text.
- Dates, times, numbers, currencies, units — through the locale formatter, not a fixed pattern; user input is parsed by the same locale rules. The wire format is fixed: ISO 8601, minor units or a decimal string. Times are stored and sent in UTC or with an offset and shown in the user's zone, unless the business ties them to a place (said in the design). A currency comes with its code.
- Server text (errors, content) comes in the user's locale: the API client sends it (`#api-client`).
- Longer translations and right-to-left (where supported) do not break the layout: no fixed widths for text.

## <a id="a11y"></a>Accessibility basics

- WCAG 2.2 AA. Every interactive element and every meaningful image has an accessible name that says what it does; decorative images are hidden from assistive technology. Native controls first; a custom one exposes its role and state explicitly.
- Contrast: text ≥ 4.5:1, large text and UI parts ≥ 3:1 — in every theme. Information is not conveyed by color alone (status — color plus an icon or text).
- A change the user must know about (an error, "saved", a result count) is announced. Focus moves into a dialog when it opens and back to the trigger when it closes.
- The user's text size or zoom and the reduced-motion setting are respected: no clipping, no autoplaying motion.
