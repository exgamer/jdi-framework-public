# Direction devops tag catalog

Tags of delivery and operation. Layer — after catalog `software`, before the stack; level rules and shared tags (`deploy-risk-flag-enabled` among them) — core catalog (`approaches/process/review-tags.md`); a finding's level lives only in catalogs (O-24). Security tags of this area — `security.md`, «Security tag catalog».

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `pipeline-gate-missing` | [ERROR] | No pipeline with build, lint and test on a merge request, or the main branch accepts a merge without it green; a deploy job does not depend on build, lint and test of the same commit; a gate ignored by `allow_failure`/`continue-on-error` without a reason | `checklist.md#ci-gates` |
| `artifact-rebuilt-per-env` | [WARNING] | The image is built again for each environment or promoted by a mutable tag instead of the digest | `checklist.md#build-once` |
| `ops-change-not-verified` | [WARNING] | A pipeline, image, manifest or infrastructure change without lint, render, dry run or plan, and without the mark what was not run | `checklist.md#ops-verify` |
| `image-build-inefficient` | [WARNING] | Single-stage image with build tools, the source copied before dependency install, no `.dockerignore`, several processes in one container | `checklist.md#image-build` |
| `config-baked-into-image` | [ERROR] | Environment config or a secret built into the image; a separate image per environment | `checklist.md#config-outside` |
| `probe-misconfigured` | [ERROR] | No readiness probe; liveness checks a dependency (DB, broker); no startup probe for a slow start; a probe path the service does not serve | `checklist.md#probes` |
| `resources-unset` | [WARNING] | A container without CPU and memory requests or without a memory limit | `checklist.md#resources` |
| `availability-unplanned` | [WARNING] | A production service with one replica, replicas on one node, no PodDisruptionBudget, a rollout that drops capacity | `checklist.md#availability` |
| `termination-unplanned` | [WARNING] | The grace period is shorter than the drain; traffic still comes after the stop signal | `checklist.md#termination` |
| `manifest-not-checked` | [WARNING] | A manifest or chart changed without lint, render, schema check or dry run | `checklist.md#manifests` |
| `environment-drift` | [WARNING] | Environments differ by code paths or manual steps; a new variable missing in some environment's deploy config | `checklist.md#env-parity` |
| `release-unobservable` | [WARNING] | A rollout without a health gate: no readiness, no error and latency check for canary or blue-green, no automatic stop | `checklist.md#release-strategy` |
| `rollback-unplanned` | [ERROR] | No rollback path: the previous artifact is not kept, the command is unknown, an irreversible step is not named | `checklist.md#rollback` |
| `migration-breaks-rollback` | [ERROR] | A schema change the old code cannot run with; a destructive change in the same release as the code; migrations run by every replica at start | `checklist.md#deploy-migrations` |
| `telemetry-gap` | [WARNING] | A new service or route without log collection, metric scrape, trace context or a dashboard | `checklist.md#telemetry` |
| `alert-not-actionable` | [WARNING] | An alert on a cause instead of a symptom, without an owner, severity or runbook; a symptom with an SLO and no alert | `checklist.md#alerts` |
| `static-cache-misconfigured` | [ERROR] | `index.html` cached long, hashed assets without a long cache, no compression | `checklist.md#static-cache` |
| `spa-fallback-misconfigured` | [WARNING] | A missing asset or API path returns `index.html` with 200 | `checklist.md#spa-fallback` |
| `backup-restore-untested` | [ERROR] | A stateful store without backups, without RPO and RTO, or without a tested restore | `checklist.md#backups` |
| `infra-not-in-code` | [WARNING] | Infrastructure created or changed by hand and not in code | `checklist.md#iac` |
| `iac-plan-unreviewed` | [WARNING] | Infrastructure applied without a reviewed plan; local state or state without a lock | `checklist.md#iac-plan` |
| `cost-unbounded` | [WARNING] | Autoscaling without a max, unlimited retention, a preview environment or temporary resource without a TTL | `checklist.md#cost` |
