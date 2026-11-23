# Exceptions — error handling

Package: `github.com/exgamer/gosdk-core/pkg/exception` (as in the reference example's `go.mod`)

## Exception types

```go
exception.NewValidationException(map[string]any{"field": "msg"}, false) // → 422
exception.NewNotFoundException(errors.New("not found"), false)          // → 404
exception.NewForbiddenException(errors.New("access denied"), false)     // → 403
exception.NewAppException(err, map[string]any{"ctx": "val"}, true)      // → 500, trackInSentry=true
```

The last `bool` parameter — whether to send to Sentry (for `NewAppException` — the third).

`ValidationException` map key — the name of a field the client sent (body, query, path parameter): `POST /tariffs/:id/set-default` without a body answers a state conflict under `id`, not under `is_default` it never sent.

Internal errors may use a struct literal:

```go
return &exception.AppException{
	Err:           err,
	Kind:          exception.ErrorKindInternal,
	TrackInSentry: true,
}
```

## When to use

| Situation | Exception |
|----------|-----------|
| Record not found | `NewNotFoundException` |
| No access | `NewForbiddenException` |
| Invalid data | `NewValidationException` |
| Unexpected error | `NewAppException` |

## In the handler

Service returns `exception.*` — `response.ErrorResponse` picks the HTTP status:

```go
result, err := h.service.DoSomething(c.Request.Context(), id)
if err != nil {
	response.ErrorResponse(c, err)

	return
}
```

Explicit calls (`response.NotFound`, `response.InternalServerError`) — only for an error built in the handler itself, without a service.

Invalid path id (`0`, negative, not a number) — **422**, like any input validation error (`../../backend/architecture/rest-api.md`, «Input validation»): convert the `validators.GetIntQueryParam` error into `ValidationException`. `response.BadRequest` (400) here — only in existing code (inherited, level — `approaches/process/review-tags.md`), new code — 422 (tag `request-missing-bounds`):

```go
id, err := validators.GetIntQueryParam(c, "id")
if err != nil {
	response.ErrorResponse(c, exception.NewValidationException(map[string]any{"id": "id должен быть положительным целым числом"}, false))

	return
}
```

## Technical error in response

http-core ≥ v1.11.0: `response.ErrorResponse` (and `InternalServerError`, the `Raw` variants) for a 5xx returns the status text in `message` and `details: null`, the full error — to the log and Sentry; nothing to close in the service. A deliberate public 5xx text (v1.11.1) — an explicit status and a plain message: `ErrorResponseUntrackableSentry(c, http.StatusServiceUnavailable, errors.New("<text for the client>"), nil)` (or `ErrorResponseWithStatus`, `exception.NewHttpException`) — goes as is; a wrapped error (`%w`), a driver error or own error type — the status text (`HTTP_ERROR_DETAILS=true` outside local — `internal-details-leak`); 4xx unchanged. Older: for a non-`AppException`/`HttpException` error — 500 with the full wrapped error text in `message` — Postgres/Redis driver text reaches the client. Closing it — developer's choice: a wrapper at the handler boundary (`exception.NewAppException` with a generic message, details — to log/Sentry) or as is. In review — tag `internal-details-leak`, level for this case — security catalog (`approaches/process/security.md`); own `err.Error()`/stack trace put into the response manually — per `../security.md` as is.

## Panic in a handler

`InitRouter` installs `gin.CustomRecovery(ErrorHandler)` from `http-core/pkg/gin` (http-core up to and including v1.1.0): a handler panic — 500, panic text in `message` and stack trace in `details`. SDK behavior, not the service's: in a service review the panic text and stack from this recovery are not an `internal-details-leak` finding, and panic-causing input is not hunted for this leak; the panic itself in service code (nil, index out of range, assertion without `ok`) — a finding under its own checklist items; one line "known SDK behavior" in the report. The service's own recovery returning panic text or stack — a finding per `../security.md` as is. Fix — in the SDK, a separate task for the package owner (`core/style.md`, «Technical mechanics — as a component»).

http-core ≥ v1.2.0: the panic response is 500 without details (`message` «internal server error», `details` `[]`), the panic — one `[ERROR]` log entry and Sentry; `HTTP_ERROR_DETAILS=true` returns text and stack — local debugging only, set in a deployed environment — `internal-details-leak`; a panic in middleware aborts the chain. Services on an older http-core — upgrade instead of an own recovery.

## Flow

```
Service → AppException → Handler → response.ErrorResponse(c, err) → JSON
```

- **Service / Domain** — returns `AppException`, knows nothing of HTTP
- **Handler** — does not inspect the error type, passes it to `response.ErrorResponse`

## In service / domain

```go
tariff, err := s.repository.GetByID(ctx, id, scope)
if err != nil {
	return nil, err
}

if tariff == nil {
	return nil, exception.NewNotFoundException(errors.New("тариф не найден"), false)
}
```

