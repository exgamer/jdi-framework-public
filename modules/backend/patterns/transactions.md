# Transactions

## When a transaction is required (decision O-8)

Same for workflow, service and domain Command: a transaction where justified, not by layer.

- **Required — when the scenario makes more than one modifying query**: to different tables (tariff + outbox row) or as separate queries to one table (clear the "default" flag on the old tariff and set it on the new one — two `UPDATE`s); via different repositories/services or several methods of one repository — the same.
- **Not needed** — one modifying query (one `INSERT`/`UPDATE`/`DELETE`, incl. a bulk `UPDATE … WHERE`) and read-only; exception — a transaction for a lock (below, «Checks before write»). One repository method call — one query (`architecture/layers.md`): no own transaction around it.
- **Not needed either — independent idempotent writes where a partial result is valid** (cleanup of expired rows in batches, a retention job): each batch is a separate query, a repeat finishes the work; a transaction over all batches would hold locks for the whole run. The reason — in «Transaction boundaries» of `design.md`.
- **The justification goes into `design.md`**, section «Transaction boundaries»: for each scenario (workflow, Command, Service) with a transaction — which modifying queries (tables) it includes; how the check before write is protected from races (`concurrency.md`: index, condition in `UPDATE`, foreign key, lock); which side effects come after commit. A scenario with one modifying query and no lock is not listed there.
- **Checks before write are not pulled into the transaction automatically.** A transaction does not protect a check from concurrent change (READ COMMITTED). The "checked — wrote" race is closed per `concurrency.md`: unique index, condition in `UPDATE … WHERE`, foreign key for a related record's existence; a lock (`FOR SHARE`/`FOR UPDATE`) — only where a DB constraint cannot do. A lock lives only inside a transaction — then the transaction is there for it, justification — section «Concurrency» of `design.md`. Order of checks before the transaction — cheap to expensive: input validator, reading own data, external system last.
- **External system data** (price limit from a registry, partner response) is read **before** the transaction: HTTP inside a transaction is forbidden («Shared»).
- An external call or publishing between steps — write to the DB (in a transaction if more than one query), outbound delivery — via outbox (`outbox.md`) or a saga with compensation.
- Bulk processing — a transaction per batch, not per whole run.
- More than one modifying query without a transaction — tag `multi-write-without-transaction` (same for workflow, service and Command). A transaction around one modifying query without a lock per `concurrency.md` — tag `needless-transaction`: remove it. Levels — tag catalog (`approaches/process/review-tags.md`).

## Shared

- **Where to open:** at the level that decides the scenario — workflow or own module's service/Command. Not in a repository — a repository method makes one query (`architecture/layers.md`, `repository-multi-query`) and has no own transaction; not in a controller/handler.
- **With what:**
  - Go — `gosdk-db-core/pkg/transaction` (`Manager*`), the consumer declares the `TxManager` interface. The manager rebinds **only repositories** to `tx` — no domain service or Command inside `fn` (their repositories are on the pool, the write bypasses the transaction) (tag `tx-bypassed-by-service`, slot `review.tags`). A workflow writes via repositories (O-7). Details — slot `sdk.topics`, topic `infrastructure/postgres`.
  - PHP — `TransactionManagerInterface::run(callable)`; not `DB::transaction` in service, Command and workflow. Where the manager comes from (SDK or own — per the SDK version), binding, test substitution and DB-level settings in a transaction (`SET LOCAL`) — slot `sdk.topics`, topic `transactions`. The transaction is on the connection — domain services inside `run()` join it (nested — savepoint).
- **No side effects inside a transaction:** HTTP to external systems, broker publishing, files, `dispatch`, cache invalidation — after commit. Need guaranteed event delivery with the write → outbox.
