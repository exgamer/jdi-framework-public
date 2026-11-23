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
- A change (POST without an idempotency key) is not retried by code: the result is unknown, a retry can do it twice. The user repeats it, or the call gets an idempotency key agreed with the other side — generated once per user action or operation and kept across its retries, so a retry after a timeout does not charge twice.

```
// bad: retry everything, forever, without delay
while (!ok) { ok = client.post("/pay", body) }
// good: idempotent call, transient error (not a response timeout), backoff with jitter, limits from config
retry(attempts = cfg.attempts, base = cfg.retryDelay, jitter = true, deadline = ctx.deadline,
      retryOn = [ConnectTimeout, ConnectionRefused, Status(502, 503, 504)]) { client.get("/prices", ctx) }
```

## <a id="batch"></a>Many calls

- External calls one by one in a loop — the API's batch method, or calls in parallel with a concurrency limit (tag `external-call-in-loop`). Unbounded parallelism overloads the other side.

## <a id="resilience"></a>Under load

- A dependency that keeps failing — a circuit breaker: after a run of failures, calls fail fast for a pause instead of waiting for timeouts; then one trial call. Thresholds — config.
- A slow dependency must not take all workers or connections — a bulkhead: its own concurrency limit or pool.
- Both only where load and a failing dependency are real (a hot path, `performance.md#hot-paths`); a rare call needs only timeout and retries.
