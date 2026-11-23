# Async

- Async is decided by the **calling** code (workflow, entrypoint, runner), not inside the service. The service executes the operation; the caller owns launch and lifecycle: when to start, who waits for completion and how (incl. on app shutdown), how to stop, where errors and crashes go. A hidden async launch in a service, unless it is its contract — tag `hidden-async-in-service`. Form in the stack (thread, queue, background job context) — slot `conventions#async`.
- A background job at the caller — only with a lifecycle; its context is not cancelled together with a request that already got its response.
- No async "just in case": a reason is needed (slow, external system, decoupling domains).
- An outgoing event with guaranteed delivery — `outbox.md`: a side effect after a write that must arrive is not a background job.

## Deferred action

An action to perform later (activate something scheduled, release a booking on timeout) is queued with a delay:

- **Enqueue — right after the write commits, first** among side effects (before notifications and publishing), so their failure does not leave the record without its deferred action. No enqueueing inside the transaction (`transactions.md`, «No side effects inside a transaction»).
- **A timer shorter than a minute** (activation within 10–120 s) — a delayed queue message with the safety cron as the fallback; a cron alone has minute resolution: then the timeout is stated as «up to a minute late» in `design.md`, not promised in seconds.
- **A safety cron** picks up overdue records (status still waiting, time has come) and performs the same action (the enqueue may fail).
- **Enqueue failure** — to the error tracker, not upward: the record is already committed, the cron will pick it up (`core/style.md`, «Errors»).
- **The action is idempotent** (conditional transition `UPDATE` — `architecture/entity.md`, «State transition»): the queued job and the cron do not interfere.

Form in the stack — slot `conventions#async`.

## Consumer (message queue handler)

An entrypoint (`architecture/layers.md`: Entrypoint layer), like a controller, with a message as input. Stack — slot `sdk.topics`: Go — topic `entrypoint/rabbit`, PHP — topic `jobs`.

- **Thin:** deserialize payload → DTO → one service/workflow call. No business logic; domain invariants are checked by the validator in the service/workflow (`workflow-trusts-transport-request`).
- **Payload is external data:** via a DTO checking required fields, not direct array/`map` key access (PHP — slot `conventions`, `#external-dto`, `array-key-unchecked`).
- **Idempotent** (`idempotency.md`): at-least-once delivery, a repeat does not create a second record or change status again — check the current state before acting (status transition — `architecture/entity.md`, «State transition»), unique index on the event's external id.
- **Two kinds of errors** (`outbox.md`): transient (external system unavailable, network) — exception/`error` upward, the message is redelivered; permanent (broken payload, no config, record not found and will not appear) — record it (status, log, tracker) and ack the message. A deserialization error is permanent.
- **Topology** (exchange, queues, bindings, DLX) is declared at app startup via the core/SDK, not lazily in the consumer and not via an own broker connection (`outbox.md`, «Forbidden»).
- **Parallelism** — `prefetch`/worker count by load (`performance.md`, `consumer-unbounded`); several workers on one queue of records — `SKIP LOCKED` (`concurrency.md`).
- **Registration at startup:** broker unavailable at startup — reconnect or fail the start, not silently skip handler registration (`consumer-registration-skipped`).
- **Manual `ack`/`nack`** are not written where the handler's result already expresses them.
