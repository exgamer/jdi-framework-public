# Concurrency: two kinds of errors

Any development — server, client, mobile app, CLI. Places and solutions on the server (locks, conditional updates, idempotency, cron on several instances) — slot `patterns` (`concurrency`); a web client's double submit and stale responses — slot `patterns` (`web-forms`, `web-optimistic`).

---

## <a id="kinds"></a>Data race and race condition

- **Data race** — two threads of one process read and write the same memory at the same time, at least one writes, without synchronization. Result: torn values, crashes, wrong state that is hard to reproduce. Where: shared fields, maps, lists, caches in memory used from threads, goroutines, workers, callbacks of a UI thread and a background thread.
- **Race condition** — a logic error: the result depends on the order of operations of **different** actors — requests, instances, workers, devices, two clicks. No shared memory is needed. Result: a limit exceeded twice, a lost update, double processing, an old response that overwrites a newer one.
- The two need different fixes: a data race — synchronization inside the process or no shared mutable state; a race condition — a rule at the shared source of truth (a database condition, an idempotency key, a version check, cancelling the older request).

## <a id="where"></a>Where to look

- A check followed by an action on the same data ("if not exists — create", "if balance ≥ x — debit"): between the check and the action another actor can act.
- Read — change — write of one record from two places.
- A repeat of the same action: a retry, a redelivery, a double click, a resend after reconnect.
- Mutable state shared by threads or tasks of one process.
- An async result applied after the state it was asked for has changed (the user switched the screen or the filter).

## <a id="rule"></a>Rule

- Every place above in the task gets a decision in `design.md` («Concurrency») or a line why it is not concurrent. The decision is tested where a test can show it (`approaches/process/testing.md`, «Concurrent spots»).
- Prefer no shared mutable state over a lock; prefer one atomic operation at the source of truth over check-then-act.
