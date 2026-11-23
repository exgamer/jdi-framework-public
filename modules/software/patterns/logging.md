# Logging

Any development — server, client, mobile app, CLI. Server specifics (stdout, request id in headers and messages, metrics) — slot `architecture` (`service`), «Logs», «End-to-end request id», «Metrics». What must not reach a log — `approaches/process/security.md#logs`. A finding's level with a tag — in the tag catalog (slot `review.tags`).

---

## <a id="structured"></a>Structured

- A log line is structured: level, time, app or service id, message, context as separate fields (`order_id=42`), not glued into the text. Why: fields are searched and counted, text is not.
- The message is constant; values go to fields: `"tariff not found", tariff_id=7`, not `"tariff 7 not found"`.
- Use the stack's logger, not raw print to the console (`debug-output-left`).

## <a id="levels"></a>Levels have a meaning

| Level | When | Example |
|---|---|---|
| ERROR | a person must act: a bug, a lost operation, a broken dependency | a payment status not saved |
| WARN | degradation the app survives: a fallback, a retry, a slow dependency | cache down, read from the source |
| INFO | a business event or a lifecycle step | order paid, service started with version X |
| DEBUG | details for development; off in production by default | request and response shape |

- An expected business error (`errors.md#kinds`) is not ERROR: it is INFO or nothing. Why: an ERROR nobody acts on teaches people to ignore ERROR.
- A request the client cancelled (`context.Canceled` in Go, the stack's equivalent — an aborted connection, `OperationCanceledException`) is not ERROR and not a 5xx: INFO or DEBUG, a 499-like status in metrics.
- An ERROR that is not propagated also goes to the error tracker (`core/style.md`, «Errors», `#error-reported`).

## <a id="request-id"></a>Correlation id

- Every unit of work (incoming request, message, job, user action) has a correlation id. It is in every log line of that work and is passed to every outgoing call, so one operation is found across processes. Server propagation — slot `architecture` (`service`), «End-to-end request id».
- An error shown to a user or client carries this id, so support finds the log (`errors.md#boundaries`).

## <a id="once"></a>Log an error once

- An error is logged once — where it is handled (the boundary or the top handler), with its context. A layer that only propagates it adds context to the error, not a log line. Why: one failure as five log lines looks like five failures.

## <a id="not-logged"></a>What is not logged

- No secrets, tokens, passwords, whole request or response bodies, personal data — `approaches/process/security.md#logs` (`sensitive-data-in-logs`).
- No large payloads on a hot path (tag `heavy-logging-hot-path`): size and cost grow with load.

## <a id="not-metrics"></a>Logs are not metrics

- A number that is watched or alerted on (rate, latency, count of failures) — a metric, not a count of log lines. A log line explains one event; a metric shows the trend (server — slot `architecture` (`service`), «Metrics»).
