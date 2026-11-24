# External calls

Any development — server, client, mobile app, CLI. An external call — anything outside the process: a partner API, own backend, another service, a payment or map SDK. Server specifics (adapter paths, provider client, webhooks, reconciliation, incoming idempotency) — slot `architecture` (`integrations`) and slot `patterns` (`idempotency`, `async`). A finding's level with a tag — in the tag catalog (slot `review.tags`).

---

## <a id="adapter"></a>Behind an adapter

- An external system is reached only through an adapter at the edge. Business code calls a port — an interface declared by the consumer (slot `architecture` (`modularity`), «Where interfaces, where scenario»; `contracts`).
- <a id="port-by-role"></a>**A port is named by its role for the consumer**, not by the vendor or the technology: `PriceLimitRepository` (data comes back), `TariffNotifier`, `EventPublisher` (sending, nothing back). No `Gateway`, `Client`, `Service` or the system name in the port name (tag `adapter-named-not-by-role`). The vendor name — only in the adapter's path or package. Server forms — slot `architecture` (`integrations`).
- The response and the request body — an integration DTO and a mapper, not a domain model or a loose map (`../architecture/contracts.md`, «External integrations»).
- One outgoing HTTP tool per project — the stack's SDK or one own component, not bare calls in every adapter (`core/style.md`, «Technical mechanics — as a component»).
- <a id="stub-adapter"></a>**A stub adapter** (before the partner's contract is settled, for a stand or a demo without the partner) — an adapter of the same port in its own package, chosen by a setting; in production it is forbidden by the startup check (`config.md#env-check`).
- Adapter settings (address, keys, timeouts, page size, concurrency, attempts) — config (`config.md#one-place`, `config.md#adapter-settings`).

## <a id="timeouts"></a>Timeout and cancellation on every call

- Every external call has a timeout (tag `external-call-without-timeout`). The timeout comes from config; the client library's default "no timeout" is not accepted.
- A call takes the caller's cancellation (context, `AbortSignal`, cancellation token): when the user leaves the screen or the request ends, the call stops.
- One operation has an overall deadline; per-attempt timeouts and retries fit inside it.

## <a id="retries"></a>Retries

- Retry only an idempotent call (GET, a call with an idempotency key, PUT/DELETE by the contract) and only a transient error: a connect timeout, a connection refused or dropped before sending, 502/503/504, 429. A `Retry-After` of 429 or 503 is respected. A timeout while waiting for the response — `#get-timeout`.
- A permanent error (4xx except 408/429, a validation or business error) is not retried (tag `external-call-without-timeout`).
- Backoff is exponential with jitter; the attempt count and the delay are in config (`config.md#adapter-settings`); all attempts fit in the overall deadline.
- <a id="get-timeout"></a>A GET that failed by a timeout while waiting for the response is not retried blindly: the other side is slow, a retry doubles its load. Retry it only when the error says the request did not arrive (connection refused, dropped before sending).
- A change (POST without an idempotency key) is not retried by code: the result is unknown, a retry can do it twice. The user repeats it, or the call gets an idempotency key agreed with the other side — generated once per user action or operation and kept across its retries, so a retry after a timeout does not charge twice. What the call's result is meanwhile — `#unknown-outcome`.

```
// bad: retry everything, forever, without delay
while (!ok) { ok = client.post("/pay", body) }
// good: idempotent call, transient error (not a response timeout), backoff with jitter, limits from config
retry(attempts = cfg.attempts, base = cfg.retryDelay, jitter = true, deadline = ctx.deadline,
      retryOn = [ConnectTimeout, ConnectionRefused, Status(502, 503, 504)]) { client.get("/prices", ctx) }
```

## <a id="unknown-outcome"></a>A change with an unknown result

- A change sent, then the connection dropped or the response timed out: the result is **unknown** — neither success nor failure (tag `change-outcome-assumed`). The operation gets the status «unknown», the user is not told «failed» (a repeat charges twice) and not «done».
- The status is settled by the other side's answer: a status request by the idempotency key or the external id, or the partner's reconciliation (slot `patterns` (`idempotency`)); until then — no blind retry and no compensation. Money, receipts, bookings — settled before the operation is closed; a status that stays unknown past its deadline — an alert for a person.
- The log line of the call carries the key (idempotency key, external id), so the operation can be found on both sides.

```
// bad: a timeout after sending is a failure — the user pays again, the first charge stays
catch (Timeout) { order.fail(); return "payment failed" }
// good: unknown until the partner answers by the key
catch (Timeout | ConnectionReset) { order.markUnknown(key); log.warn("payment unknown", key); queue.checkStatus(key) }
```

## <a id="connection-reuse"></a>Connections in a long-lived process

- A process that lives long (a queue worker, a resident app server — Octane, Swoole, RoadRunner, a Go service, a mobile app) keeps a pooled keep-alive connection; the partner or a proxy closes it after its idle timeout, and the next request on it fails or hangs (tag `stale-connection-reuse`). The pool's idle time is below the other side's idle timeout (from its documentation or a measurement; unknown — a few seconds), or a rare changing call goes without reuse (a new connection, `Connection: close`).
- A failure on a reused connection before sending is a transient error (`#retries`); after sending — `#unknown-outcome`, not a retry.
- Stack settings of the HTTP client and of the resident server — the stack module's slot `patterns` / `conventions`, by link here.

## <a id="batch"></a>Many calls

- External calls one by one in a loop — the API's batch method, or calls in parallel with a concurrency limit (tag `external-call-in-loop`). Unbounded parallelism overloads the other side.

## <a id="resilience"></a>Under load

- A dependency that keeps failing — a circuit breaker: after a run of failures, calls fail fast for a pause instead of waiting for timeouts; then one trial call. Thresholds — config.
- A slow dependency must not take all workers or connections — a bulkhead: its own concurrency limit or pool.
- Both only where load and a failing dependency are real (a hot path, `performance.md#hot-paths`); a rare call needs only timeout and retries.
