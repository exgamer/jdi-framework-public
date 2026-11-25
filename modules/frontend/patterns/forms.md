# Forms

Form of a create/edit screen for any web stack; form library (VeeValidate, React Hook Form, Formik, framework forms) — the stack's slot `conventions`. A tag's finding level — `review-tags.md`.

---

## Shape

- A form that saves itself is a feature: takes an `id` (empty — create), loads the record, saves, emits `saved` / `cancelled`. The page decides where to go next.
- Values — one form model typed by the request DTO; the mapping record → form model → request body is explicit (dates, money, empty strings → `null`).
- Initial values — from a default object, not scattered literals.

## <a id="submit"></a>Submit

```
submit:
  if busy → return
  busy = true; fieldErrors = {}; formError = null
  try   → await entity API; show success; invalidate affected queries; emit saved
  catch → validation error (422/400 with fields) → fieldErrors = response.fields
          other → formError = localized message; report to the tracker
  finally → busy = false
// bad: catch → toast(e.response.data.message) — field errors lost, raw server text shown
```

- <a id="lock"></a>The submit button is **disabled while busy and shows progress**; Enter and a second click do not send a second request (`response-race`). Delete in a row — a per-row busy flag (`busyIds.has(id)`), not one global flag.
- <a id="field-errors"></a>**Server validation errors go to their fields**, not only a toast and never a redirect; errors are reset at the start of a new submit, not only on success (`validation-errors-not-on-fields`). A server error without a field — a message above the form.
- Client validation mirrors the server's rules for fast feedback (required, length, format) and never replaces them; the rule source is one (shared schema or the API contract), not two diverging copies.
- A field shows its error after blur or submit, not while the user is still typing the first character.

## <a id="reset"></a>Reopening and leaving

- An edit form opened for **another record** reloads it and resets values and errors (watch the `id`, run immediately on mount) — otherwise the previous record's data stays (`stale-form-state`).
- Unsaved changes — a confirmation before closing the modal or leaving the route.
- After a successful save of a modal form — the form state is cleared before the next open.

## Fields

- Each field has a visible label linked to the input (`label for`, `aria-describedby` for the error and hint) — `a11y-violation`.
- Input types match data (`email`, `tel`, `number` only for real numbers — not for IDs, phone numbers or codes with leading zeros); `autocomplete` attributes for personal data.
- Selects with remote options — search with debounce and cancellation, the selected value shown even if it is not on the current options page.
- Dates and money — locale formatter for display and input, fixed wire format for the API — slot `patterns` (`code-client`), `#i18n`.
- File upload — type and size checked on the client for feedback, enforced by the server; progress and cancel for large files.

## Large forms

- Sections or steps; a multi-step flow keeps state across steps and validates each step before going on.
- Autosave of a draft (debounced, persisted locally or as a server draft) — when losing input is costly (a long description); the user sees "saved" / "not saved".
- Inline editing (a field edited in place, like an issue title) — the same submit pattern per field: busy, field error, rollback to the old value on failure (`optimistic.md`).
