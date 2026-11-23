# Performance principles

Any development — server, client, mobile app, CLI. No optimizing "just in case", but **no knowingly slow code**. Server queries, cache, async — slot `patterns` (`performance`); a web client — slot `patterns` (`web-performance`). A finding's level with a tag — in the tag catalog (slot `review.tags`).

---

## <a id="hot-paths"></a>Hot paths and budgets

- Analyst, in `requirements.md` («Non-functional»): which operations are frequent or bulk (a check on every order, a list on the home screen), expected volumes (rows, requests per second, export size, items on a screen) and an acceptable response time, if the business sets one.
- Architect, in `design.md`, for hot paths: the budget and how it is met — calls to storage and external systems per operation, what is cached, what goes to the background.
- No volume data — a question, not "we'll see how it goes".

## <a id="measure"></a>Measure first

- A change made for speed starts from a measurement: a profile, a benchmark or a timing on realistic data. Without a number it is a guess, and the code gets harder for nothing.
- After the change, the same measurement shows the gain; the numbers go into the result.
- A hot path in doubt — a benchmark or a profile of the stack, not reasoning.

## <a id="memory-cpu"></a>Memory and CPU

| Rule | Tag |
|---|---|
| Large selections and files — streamed or in parts, not whole into memory (export, import, reports, a long list on a screen) | `load-all-into-memory` |
| Repeated heavy work in a loop (parsing, regex compile, config lookup, reflection) — move out of the loop or compute once | `repeated-work-in-loop` |
| Large payloads are not logged on a hot path | `heavy-logging-hot-path` (`logging.md#not-logged`) |
| <a id="io-in-loop"></a>I/O per item in a loop over data — storage, cache, an external API, files: one call for the set (by a set of ids, a batch write, a list endpoint), otherwise bounded parallelism; gather the data before the logic (`../architecture/modularity.md#read-decide-write`). Server form — the database N+1 (slot `patterns` (`performance`), «Database»); a web client and a mobile app — «Lists in one request» of their `data` topic. Mechanical: the stack analyzer or the direction's line rules mark a call in a loop as a candidate | `external-call-in-loop`; storage — `n-plus-one-query` |
| <a id="bounded-read"></a>A list read from any source — storage, an API, a local database — bounded: a page or a limit; «everything» — only for a set known to stay small | `unbounded-query` |
| Filters, aggregates, sorting over a large set — where the data lives (the query, the API's filter), not by loading the set into memory | `aggregation-in-memory` |
| Only the needed fields of a large set: no heavy text, JSON or binary fields in a list | `select-heavy-columns` |

## <a id="check"></a>How to check

- Developer: the rules above on own code; for a hot path with a budget — a measurement.
- QA: hot paths with a budget — a check on a near-real data volume; a load test — when `requirements.md` asks for it.
