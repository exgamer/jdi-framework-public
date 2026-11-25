# Errors and UI states

What the user sees when something is loading, empty or broken. Core rules on errors — `core/checklist.md`, «Errors». A tag's finding level — `review-tags.md`.

---

## <a id="states"></a>Every data screen has states

The rule — slot `patterns` (`code-client`), `#screen-states`; the web set:

| State | Shows |
|---|---|
| Loading (first) | skeleton of the final layout, not a spinner over an empty page; reserved size, no layout shift |
| Refreshing | the current data + a small indicator |
| Empty | why it is empty and the next action ("Create the first issue") |
| Empty with filters | "Nothing found" + reset filters |
| Error | a localized message + "Retry"; details for support (request ID), not a stack trace |
| No permission | a clear message, not an empty list and not an error |
| Not found | a 404 view for a missing record by id |
| Partial | a failed optional block shows its own error, the rest of the page works |

Missing states — `missing-ui-states`.

## <a id="where"></a>Where an error is handled

- **API client** — normalizes the error, handles 401/403 once (`architecture/data.md#api-client`).
- **Screen / widget** — shows the error state with retry for its data.
- **Action** — a toast or a form error for a failed change; the UI returns to the state before the action (`optimistic.md`).
- **Error boundary / global error page** — an unexpected render error or a fatal data error of a page; the user can go back or reload.

`try/catch` — only where the screen continues to work (an optional block, an action); otherwise the error goes up to the boundary. An empty `catch {}` — `error-swallowed-silently`.

## <a id="report"></a>Reporting

- Tracker with context, no secrets or personal data, a localized message by error kind — slot `patterns` (`code-client`), `#screen-states` (`error-not-reported`).
- API errors go to the tracker from one place — the API client. Expected answers (401, 403, 404, 422) and a cancelled request (`AbortError`) are not sent. Why: they are flow, not faults, and drown real errors.
- The request path is sent with ids replaced (`/orders/12` → `/orders/:id`), so one error groups as one issue; no request or response body.
- The tracker user — only the id and roles; set to `null` on logout (`architecture/state.md#reset`).
- A 200 answer that leaves the app without a required context (the user has no available tenant or object) — an event to the tracker and the no-permission state, not an empty screen.
- `console.log` is not left in committed code (`debug-output-left`).

## <a id="network"></a>Network

- Offline — a banner; a change is not silently lost — slot `patterns` (`code-client`), `#offline-queue`.
- Timeouts and retries — slot `patterns` (`code-external-calls`), `#timeouts`, `#retries`: automatic retries — only of reads, by the query layer; a change is retried by the user or with an idempotency key agreed with the backend; a long operation — a job with progress, not a hanging request.
