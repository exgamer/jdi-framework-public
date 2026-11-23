# DB migrations

- One migration — one logical change, the one its file name states (a column with its comment, a table with its indexes, a drop and its replacement); name — what it does (`add_grace_minutes_to_tariffs_table`, `create_fiscal_receipts_table`).
- Applied by a separate binary or console command, not by the server at startup; layout and runner — slot `structure`, «Migrations».
- PHP: `Infrastructure/Postgres/{D}/Providers/database/migrations/`, table schema — as in the project (in the reference example — the subproject schema, `parking.tariffs`).
- A new `NOT NULL` / new enum value / type change — first find out what the column holds on stage/prod; a default or backfill is needed.
- Extending a shared enum type or `CHECK` list — up: the values the database holds now (read at migration time from the catalog) ∪ own; down: removes only own; never `DROP` + `ADD` with a fixed list (it drops values other migrations added).
- A foreign key is declared explicitly wherever a relation exists, with explicit `UPDATE`/`DELETE` behavior (default `RESTRICT`); columns for filters, sorting and uniqueness — indexed in the same migration (`performance.md`, `missing-index`); a low-selectivity filter (status, flag) applied inside a selection already narrowed by an indexed scope column (`parking_id`) — no own index, a composite one — only if the query plan needs it.
- Several statements in one migration (table and indexes) — in the migration's transaction (a retry does not fail on "already exists"). Go: the SDK migrator (`gosdk-db-core` `migration.Run`) runs without a transaction — `tx.Transaction(...)` inside `Migrate`. `CREATE INDEX CONCURRENTLY` does not work in a transaction — a separate migration.
- A data migration (encrypting credentials, moving data) — a separate migration, reversible where possible.
- Dropping a column/table that code reads — in two releases: first the code stops reading, then the migration.
- Any schema change (including a new table inside the service) — approval before code (`approaches/process/planning.md`, «Approval before code»), format — section «DB schema» below.

## DB schema

Any DB structure change is shown as a **separate item** (not a line among other questions) as a table — per each new or changed table:

| Table | Field | Type | NULL | Default | Purpose | Rule (R*) | Index / FK / uniqueness — and why |
|---|---|---|---|---|---|---|---|

<a id="constraint-names"></a>A unique, check or foreign key constraint the code tells apart (a repository maps a unique violation or a failed check to a domain error by the constraint name) — its name in column «Index / FK / uniqueness», in the project's form (`{table}_{columns}_unique`, `{table}_{column}_check`); the migration uses exactly that name.

<a id="index-per-filter"></a>Every new list filter, sort and JOIN — an index row in the table or "index not needed" with a volume-based argument; no "up to the developer": the index for a filter must be in the same migration (`missing-index`). A schema as a phrase rather than a table — the design is not ready.

Below the table: what changes in existing data (backfill, new `NOT NULL`, new enum values), rollout order (expand/contract, items above) and **rollback**. Dropped fields and tables — separate rows marked "dropped". The approved schema — section «DB schema» in `design.md`; the migration is written strictly per it, a divergence — re-approval.
