# Concurrency: data race and race condition

Two classes of errors — **data race** and **race condition**, what each is — slot `patterns` (`code-concurrency`), `#kinds`. On the server:
- **Data race** — mostly Go (goroutines); in PHP — only state shared between requests under Octane.
- **Race condition** — both stacks: double redemption, lost update, double message processing, two concurrent cron runs.

**When needed**: the architect marks concurrent spots in `design.md` (section «Concurrency») — the rules below are mandatory for them. None — one line "no concurrent spots: …".

---

## Where to look for concurrency

| Sign in the task | Typical race |
|---|---|
| Counter, limit, remainder, balance ("no more than N times", "debit") | limit exceeded, negative remainder |
| Uniqueness check before insert ("code is unique", "one active record") | two identical under parallel requests |
| Status change ("paid → refund", "active → disabled") | double transition, transition from a wrong status |
| Redelivery: webhooks, callbacks, queue messages, client retries | double processing |
| Read — modify — write of one entity from two places (admin + background) | lost update |
| Checking a related record's state before the transaction ("parking is active", "not soft-deleted") | a record created under a related record that was concurrently deactivated/deleted |
| Cron/console, several service instances | two concurrent runs |
| Outbox / job queue with several workers | one record taken by two |
| Hot key cache | simultaneous miss → avalanche of DB queries (stampede) |
| Goroutines, background workers, shared maps/slices/fields (Go) | data race |

## Race condition — solutions (simplest first)

| Situation | Solution | Tag on violation |
|---|---|---|
| Counter/limit | atomic `UPDATE … SET used = used + 1 WHERE id = ? AND used < limit` + checking the affected row count; not "read — check in code — write" | `race-on-counter` |
| Uniqueness | a **unique index** in the DB + handling the violation error as a business error; a check in code — only for a clear message, not as protection | `race-on-uniqueness` |
| Status change | conditional update `UPDATE … SET status = :new WHERE id = ? AND status = :expected` (0 rows — already changed) or `SELECT … FOR UPDATE` in a transaction | `race-on-status` |
| Related record state (is it active, not deleted) | a foreign key covers only existence, not state. Check — before the transaction; the race between check and write — a decision in «Concurrency» of `design.md`, one of two: **(a) accept** — stating how the consequence is handled (e.g. a deactivation event consumer removes related records, a cron reconciliation), or **(b) `SELECT … FOR SHARE`** on the related record inside the write transaction. Option (a) — **always a question to the user** (below, «Risk acceptance») | `race-on-related-state` |
| Several rows locked in one transaction | one order for every scenario touching them — by ascending id (`SELECT … WHERE id IN (…) ORDER BY id FOR UPDATE`) | `lock-order-inconsistent` |
| Redelivery | **idempotency**: key (external event ID, `order_id`) + unique index; a repeat returns the previous result (`idempotency.md`) | `missing-idempotency` |
| Concurrent editing | optimistic locking: column `version`, `UPDATE … WHERE id = ? AND version = :v` → 0 rows = conflict (409) | `lost-update` |
| Several workers on one queue of records (outbox, jobs) | `SELECT … FOR UPDATE SKIP LOCKED` with a batch limit; status "processing" with a return timeout | `double-processing` |
| Cron on several instances | run lock: Laravel `withoutOverlapping()` / `onOneServer()`; Go — Postgres advisory lock (`pg_try_advisory_lock`) or Redis `SET key token NX PX ttl` with a token check on release | `cron-overlap` |
| Distributed lock around an operation | only if nothing above fits; Redis `SET NX PX` with a unique token and TTL longer than the operation, release — only with own token; Laravel — `Cache::lock()->block()` | `unsafe-distributed-lock` |
| Cache stampede | a short lock for refilling the key or serving the stale value while refilling — only for truly hot keys | `cache-stampede` |

Order of preference: **DB constraint (unique index, conditional UPDATE) → transaction with `FOR UPDATE` → optimistic version → distributed lock**. An in-process lock (mutex) **does not protect** from races between requests/instances — `in-process-lock-for-distributed`. After `SELECT … FOR UPDATE` every condition checked before the lock (owner, project, status, not deleted) is checked again on the locked row — the row may have changed while waiting.

### Risk acceptance

"We accept the race" — not the architect's or developer's decision: the architect puts it into «Open questions» of `design.md` with options (accept — how the consequence is handled / protect — how) and a recommendation, the user decides. Until answered, the spot is open. An "accepted risk" comment in a reference example is that example's decision, not permission to accept a risk without asking. A risk accepted without the user's answer — in review tag `race-risk-accepted-silently`.

Inside a transaction with a lock — only short work: no external calls (they hold the lock), `transactions.md`.

## Data race — Go

| Rule | Tag |
|---|---|
| Shared mutable memory between goroutines (map, slice, struct field, counter) — under `sync.Mutex`/`RWMutex`, via `sync/atomic`, or owned by one goroutine passing via a channel; a plain `map` under concurrent writes panics | `data-race` |
| Loop variable and closure in a goroutine: pass the value as a parameter, do not capture a mutable variable (before Go 1.22 — mandatory) | `goroutine-loop-capture` |
| Structures shared between requests (services, repositories, in-memory caches) — no mutable state after the constructor; request state — in parameters and `ctx` | `shared-mutable-state` |
| Goroutine: who waits (`sync.WaitGroup`/`errgroup`), how it stops (`ctx`), where errors and panics go (`errorreporter`, not only the log); work that outlives the request — on `context.WithoutCancel(ctx)`; bounded parallelism. A side effect after a write that must arrive — outbox, not a goroutine (`outbox.md`); exception — a timeout goroutine around a call without `ctx` (slot `conventions`, `#goroutine-lifecycle`) | `unbounded-goroutines` |
| Channel: who closes (only the sender, once), no send to a closed channel, no endless block without `ctx.Done()` | `channel-misuse` |
| Tests of a package with goroutines/shared state — with `-race` (the check gate adds it for such a change, `selfcheck.py`; by hand — `go test -race` on the package); a race found by the detector — `data-race` | `data-race` |

## Data race — PHP

PHP-FPM isolates requests. Under **Octane/Swoole** (long-lived worker): no request-dependent static/singleton state (`LogContext::clear()` in middleware, no `static` caches with user data) — `octane-state-leak`.

## Who and how

| Role | What it does |
|---|---|
| Analyst | "simultaneous" and "repeat" scenarios in `requirements.md` (S*.a): two buyers, two clicks, a repeated callback |
| Architect | section «Concurrency» in `design.md`: concurrent spots from the table above and the chosen solution for each; "accept the risk" — only as a question to the user in «Open questions» («Risk acceptance») |
| Security engineer | races on money/limits/statuses — threats in `threats.md` (double charge, limit bypass) |
| Developer | implements the chosen solutions; Go code with goroutines/shared state — `go test -race` |
| QA | for each concurrent spot — a test with parallel requests/redelivery (integration, on a real DB) |
| Review | per the tables above, tags from there; levels — tag catalogs (`approaches/process/review-tags.md` and the stack's slot `review.tags`; Go concurrency tags — in the Go language catalog) |
