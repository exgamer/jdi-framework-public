# Backups and restore

Any stateful store: databases, object storage, volumes, queues with durable data, secrets store. Protection of backups — `security.md#backups`. A tag's finding level — `review-tags.md`.

---

## <a id="targets"></a>Targets

- Per store: **RPO** (how much data may be lost) and **RTO** (how long restore may take), agreed with the owner and written next to the service (README or runbook) (`backup-restore-untested`).
- The backup method follows the RPO: point-in-time recovery (WAL archiving, binlog, managed DB PITR) for minutes; a daily snapshot only where a day of loss is accepted.
- Retention: daily for 7–30 days, weekly/monthly longer if the business or law needs it; the retention is set, not unlimited (`patterns/cost.md`).

## <a id="method"></a>Method

- A managed DB — its automated backups and PITR on, plus a copy outside the provider account or region for disasters.
- Self-hosted DB — a logical dump for small data, a physical backup tool (pgBackRest, WAL-G, Percona XtraBackup) with PITR for large data; a volume snapshot alone is not consistent without the DB's support.
- Object storage — versioning and a lifecycle rule; replication to another region for critical data.
- Kubernetes state that is not in git (PVCs, cluster resources made by operators) — Velero or the platform's snapshot tool; everything else is restored from git.
- Backups are encrypted, kept in another account or with object lock (`backup-unprotected`).

## <a id="restore"></a>Restore

- A restore is tested on a schedule (monthly or per the RTO), by a job into a separate environment: the data opens, row counts and a checksum query match, the app starts on it; the time is compared with the RTO.
- Backup freshness is a metric with an alert: the last successful backup older than the interval — a page or a ticket per severity.
- The runbook has the restore steps with commands, including PITR to a timestamp.
- Before a destructive migration or a bulk data change — an on-demand backup or snapshot, its id in the release notes (`patterns/release.md#migrations`).
- Personal data in backups follows the same retention and deletion rules as production; a restored copy for testing is masked. Data erased in production (password hashes, a user's personal data) stays in backups until their retention ends — the retention is the erasure term stated to the user, or erasure is replayed from an erasure log after a restore.
