# Releases, rollback, migrations in deploy

How a new version reaches users and how it goes back. A flag or cron enabled for the first time on old data — core tag `deploy-risk-flag-enabled` (`approaches/process/review.md`, «Beyond the diff»). A tag's finding level — `review-tags.md`.

---

## <a id="flow"></a>Delivery flow

- The branch flow — slot `org.git` (core `approaches/process/git.md`). The organization has no flow — recommend trunk-based development: short-lived branches (a day or two), merged to main behind a flag when unfinished; no long release branches except a supported old version.
- Small batches: one change per MR and per deploy; a deploy is routine, several a day where the team can.
- A preview environment per MR (`architecture/environments.md#environments`) for review and e2e before merge.
- Delivery is measured by DORA metrics: deployment frequency, lead time for changes, change failure rate, time to restore. Sources — the pipeline (deploy events with the commit), the incident tracker; a dashboard per team, not per person.

## <a id="strategies"></a>Strategies

Pick by risk; every one watches health and stops itself (`release-unobservable`). A refactor or a migration task — no canary, traffic percentages or feature flags: the route moves in one deploy (core `approaches/process/stack-migration.md`, O-19; slot `patterns` (`code-config`), `#feature-flags`).

| Strategy | When | Health gate |
|---|---|---|
| **Rolling** | default for a stateless service with compatible versions | readiness probe; `kubectl rollout status` / `helm --rollback-on-failure` (Helm 3 `--atomic`) fails the job |
| **Blue-green** | an all-at-once switch, fast rollback, a version pair that must not mix | smoke tests on green before the switch; the switch is one router or Service change; blue kept until the watch period ends |
| **Canary** (progressive delivery) | risky change, real traffic needed to judge | a share (5 % → 25 % → 100 %) with an automated analysis of error rate and latency against the stable version (for example Argo Rollouts, Flagger, the mesh); a breach — automatic rollback |
| **Feature flag** | separate deploy from release; a change by user group | the flag is off on deploy, turned on in steps; a metric per flag state |

- Two versions run side by side during any rollout: API, events and the schema are compatible both ways (old ↔ new).
- A watch period after a release: dashboards with deploy markers (`architecture/observability.md#signals`); the release is done after it, not at "pods are ready".
- Releases in working hours of the owning team, not before a weekend or a holiday — unless the team decided otherwise for a fix.

## <a id="rollback"></a>Rollback

- The previous artifact stays deployable: images are not deleted from the registry for the retention period, the previous Helm revision or GitOps commit exists (`rollback-unplanned`).
- The rollback is one known action: `helm rollback <release> <rev>`, `kubectl rollout undo`, a revert commit in the GitOps repo, a router switch back for blue-green; a pipeline job runs it.
- Rollback = redeploy the previous artifact (digest) with its config; not a rebuild of an old commit.
- Roll back first, debug later: a release that breaks an SLO goes back without waiting for the root cause.
- An irreversible step (a destructive migration, a message format change consumers already read, an external API call with effects) — named in the MR before the release, with what "rollback" means then (roll forward with a fix).
- Rollback is tested: on staging the previous version deploys over the new one with the new schema.

## <a id="migrations"></a>Migrations in deploy

Schema rules (one change per migration, indexes, DB schema approval) — the server direction, slot `patterns` (`migrations`); here — order in the delivery (`migration-breaks-rollback`):

- **Expand → migrate → contract**: release 1 adds (new column nullable or with a default, new table); code writes both and reads new with fallback; a backfill runs as a separate job in batches; release N (after the old code is gone) drops the old.
- The migration is compatible with the code currently running: the old version keeps working after the migration and before its pods are replaced.
- Migrations run **once per release**, before the new code rolls out: a pipeline job, a Kubernetes `Job` as a Helm `pre-upgrade` hook or Argo CD `PreSync` hook. Not at the start of every replica: N replicas race, and a slow migration fails the probes.
- A long or locking change (index on a big table, column type change) — online form (`CREATE INDEX CONCURRENTLY`, a tool like gh-ost/pt-online-schema-change) and a lock timeout (`SET lock_timeout`); run at low traffic.
- A failed migration stops the release: the deploy job does not continue to the code rollout.
- A backup or snapshot before a destructive or data migration on production (`patterns/backups.md`).

## <a id="flags"></a>Feature flags

Only new functionality, one flag client with a safe default, owner and removal date, removal after full rollout — slot `patterns` (`code-config`), `#feature-flags` (`feature-flag-debt`); not in a refactor or a migration (`#strategies`). Here — operations.

- A flag service, when the project has one: Unleash, LaunchDarkly, an OpenFeature provider.
- Kinds: release (short-lived), ops kill switch (long-lived, documented), experiment, permission.
- Flag state changes are logged (who, when) and visible on dashboards like deploys.
