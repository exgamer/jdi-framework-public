# Performance: code and queries

Principles of any development — hot paths and budgets, measure first, memory and CPU — slot `patterns` (`code-performance`). Here — the server: database, cache, async, stacks. Violations — review findings with tags (column «Tag»).

---

## Hot paths and budgets

Who writes volumes and budgets — slot `patterns` (`code-performance`), `#hot-paths`. On the server the architect's budget also names, per hot path, the indexes and what goes to a queue.

## Database

| Rule | Tag |
|---|---|
| **No N+1**: related data — one query by a set of ids (`WHERE id IN (…)`), not a query in a loop (the general rule — slot `patterns` (`code-performance`), `#io-in-loop`) | `n-plus-one-query` |
| A list endpoint — **pagination** with an upper bound on `per_page` (≤ 100) (the general rule — `code-performance`, `#bounded-read`) | `unbounded-query` |
| **Index for the query**: filters, sorting, JOINs, foreign keys, uniqueness conditions — an index in the same migration as the query; a composite one — in order of selectivity and conditions; a low-selectivity filter inside a selection narrowed by an indexed scope — without its own index (`migrations.md`) | `missing-index` |
| A new heavy query (JOIN of several tables, aggregate, full-text, large `IN`) — checked with `EXPLAIN` on realistic data; a seq scan over a large table — a finding | `query-not-explained` |
| Aggregates, filters, sorting — in SQL; only needed columns in a list, no `SELECT *` with heavy JSON/text (the general rule — `code-performance`, `#memory-cpu`) | `aggregation-in-memory`, `select-heavy-columns` |
| Bulk operations — in batches (`chunk`/`cursor`/`LIMIT … OFFSET`→keyset), insert/update in batches (`upsert`, batch insert), not row by row in a loop | `bulk-operation-not-chunked` |
| `COUNT(*)` over a large table on every list request — deliberately (cache, approximate counter, keyset without a total) | `expensive-count` |
| Deep pagination (`OFFSET` of tens of thousands) on a frequent endpoint — keyset (`WHERE id < :last ORDER BY id DESC LIMIT n`) | `deep-offset-pagination` |
| Every DB query — with a **timeout**, plus a connection timeout; the mechanism (per query or once per connection) — slot `conventions` of the stack | `query-without-timeout` |
| **A short transaction**: no external HTTP, publishing, files, `sleep` inside (`transactions.md`) | `long-transaction` |
| Concurrent counters, uniqueness, statuses, retries — per `concurrency.md` | `race-on-counter` etc. |

## Cache

| Rule | Tag |
|---|---|
| Cache principles (owner, key, TTL and invalidation, errors not cached) — slot `patterns` (`code-caching`) | `cache-without-invalidation`, `cache-key-incomplete`, `cache-stores-errors` |
| Hot reads — cache-aside per `cache.md`; the key also has the service prefix | `cache-key-incomplete` |
| Cache does not replace an index: a slow query is fixed in the DB first | — |

## External calls and async

| Rule | Tag |
|---|---|
| External calls in a loop, timeouts, retries — slot `patterns` (`code-external-calls`). Bounded parallelism: Go — a goroutine pool; PHP — `HttpConcurrentBuilder` / `ConcurrentRequestManager` | `external-call-in-loop`, `external-call-without-timeout` |
| Heavy work (export, mass mailing, recalculation) is not done synchronously in an HTTP request — queue/background job, respond immediately | `heavy-sync-in-request` |
| Consumer: `prefetch` by load, batch processing where possible, idempotent | `consumer-unbounded` |

## Memory and CPU

| Rule | Tag |
|---|---|
| Streaming large data, no repeated heavy work in a loop — slot `patterns` (`code-performance`), `#memory-cpu` | `load-all-into-memory`, `repeated-work-in-loop` |
| State in process memory as a cache/counter (breaks with 2+ instances, leaks under Octane); «we run a single instance» is not an answer — the number of instances is a deployment setting, not a code guarantee: Redis or the DB | `in-memory-state-not-shared` |
| Logs on a hot path — slot `patterns` (`code-logging`), `#not-logged` | `heavy-logging-hot-path` |

## Stack specifics

<a id="stack"></a>Allocations, parallelism, batches and large selections of a language or framework, the SDK's pagination and slow-query helpers, local profilers — slot `conventions` of the stack module (its performance items) and slot `sdk.capabilities`.

## How to check

- Developer: the items above and slot `patterns` (`code-performance`), «How to check»; for new heavy queries — `EXPLAIN`.
- Review: per the tables above, tags from there; each tag's level — the tag catalogs (`../review-tags.md`, «Performance, cache, lists»; shared tags — slot `review.tags` of the software direction).
