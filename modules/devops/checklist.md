# Direction devops checklist

One-line hard rules of delivery and operation of any service, independent of the stack and vendor (tool names are examples, not requirements): CI/CD (GitHub Actions, GitLab CI and others), container images, Kubernetes and Helm, compose, reverse proxy, infrastructure as code. Layer — after checklist `software`, before the stack. How to read it and marks **E**/**W**/**I** — `core/checklist.md`, intro. Details — slot `architecture` (`ops-*`) and slot `patterns` (`ops-*`); security measures — `security.md`. What the service code itself must have (logs to stdout, healthcheck endpoints, graceful shutdown, pools, build version, startup config check) — the server direction, slot `architecture` (`service`); here — how delivery and the platform use it.

## CI/CD

- <a id="ci-gates"></a>**E** A merge request runs the build, linter and tests, and the main branch is protected: merge only with that pipeline green; a deploy runs only after the build, linter and tests of the same commit passed; a manual deploy of an artifact that skipped the gates — no; a failed gate stops the pipeline, not `allow_failure`/`continue-on-error` without a reason in a comment (`pipeline-gate-missing`). — `patterns/ci.md#gates`
- <a id="build-once"></a>**W** One artifact per commit: the image is built once, tagged by commit and promoted between environments by digest, not rebuilt per environment (`artifact-rebuilt-per-env`). — `architecture/environments.md#promotion`
- <a id="ops-verify"></a>**W** A change of pipeline, image, manifest or infrastructure is checked before the result: lint, render, dry run, plan — the commands of `patterns/ci.md#local-check`; what was not run — stated in the result (`ops-change-not-verified`). — `patterns/ci.md#local-check`

## Images and containers

- <a id="image-build"></a>**W** Image: multi-stage build, dependency layers before the source copy, `.dockerignore`, no build tools and caches in the runtime stage, one process per container (`image-build-inefficient`). — `patterns/containers.md#build`
- <a id="config-outside"></a>**E** Environment config and secrets come at run time (env, mounted files, a secret store), not baked into the image; the same image runs in every environment (`config-baked-into-image`). — `architecture/environments.md#config`

## Kubernetes and runtime

- <a id="probes"></a>**E** Probes: readiness checks what the instance needs to serve, liveness — only the process itself (not the DB); a slow start — a startup probe; probe paths match the service endpoints (`probe-misconfigured`). — `patterns/kubernetes.md#probes`
- <a id="resources"></a>**W** Every container has CPU and memory requests and a memory limit; values come from measurement, not a copy (`resources-unset`). — `patterns/kubernetes.md#resources`
- <a id="availability"></a>**W** A production service: 2+ replicas spread over nodes, a PodDisruptionBudget, a rolling update without capacity loss (`availability-unplanned`). — `patterns/kubernetes.md#availability`
- <a id="termination"></a>**W** Termination: the grace period is longer than the service drain time; traffic stops before the process does (`termination-unplanned`). — `patterns/kubernetes.md#termination`
- <a id="manifests"></a>**W** Manifests and charts are checked before apply: `helm lint`/`helm template`, a schema check, a server-side dry run or diff (`manifest-not-checked`). — `patterns/kubernetes.md#check`

## Environments

- <a id="env-parity"></a>**W** Environments differ only by config and size, not by code paths or manual steps; a new env variable — in every environment's deploy config in the same change (`environment-drift`). — `architecture/environments.md#parity`

## Releases

- <a id="release-strategy"></a>**W** A rollout watches health signals and stops itself on errors: rolling with readiness, blue-green or canary with an error and latency gate (`release-unobservable`). — `patterns/release.md#strategies`
- <a id="rollback"></a>**E** Every release has a rollback path: the previous artifact is kept, the rollback command is known, an irreversible step is named before the release (`rollback-unplanned`). — `patterns/release.md#rollback`
- <a id="deploy-migrations"></a>**E** A schema change is compatible with the old and new code (expand → migrate → contract); migrations run once per release as a separate job, not by every replica at start (`migration-breaks-rollback`). — `patterns/release.md#migrations`
- <a id="flags"></a>**I** A release flag — the rule of software [#feature-flags](../software/checklist.md#feature-flags) (`feature-flag-debt`); flag kinds and logged state changes — `patterns/release.md#flags`.

## Observability

- <a id="telemetry"></a>**W** A new service or route is visible: logs are collected, metrics are scraped, traces carry the request context, dashboards show RED per service and USE per resource (`telemetry-gap`). — `architecture/observability.md#signals`
- <a id="alerts"></a>**W** An alert is on a user symptom or an SLO burn rate, has an owner, a severity and a runbook link; no alert nobody acts on (`alert-not-actionable`). — `architecture/observability.md#alerts`

## Reverse proxy, edge and static

- <a id="static-cache"></a>**E** Static files: hashed assets — long `immutable` cache; `index.html` and other entry files — `no-cache`; compression on (`static-cache-misconfigured`). — `patterns/proxy.md#cache`
- <a id="spa-fallback"></a>**W** SPA fallback returns `index.html` only for page routes; a missing asset or API path gets 404, not `index.html` with 200 (`spa-fallback-misconfigured`). — `patterns/proxy.md#spa`
- <a id="edge"></a>**W** The edge (reverse proxy, gateway, ingress, CDN) in front of public routes: rate limits, a body size limit and explicit timeouts (`edge-limits-missing`); security headers and HSTS (`proxy-security-headers-missing`); CORS in one place — the edge or the service (`cors-set-twice`); TLS 1.2+ (`weak-tls-config`). **E** Admin, metrics, health and debug ports and paths not routed from the internet (`admin-surface-exposed`). — `patterns/proxy.md#edge`

## Data, infrastructure, cost

- <a id="backups"></a>**E** Every stateful store has backups with a set RPO and RTO, kept apart from production access, and a restore tested on a schedule (`backup-restore-untested`). — `patterns/backups.md`
- <a id="iac"></a>**W** Infrastructure lives in code (Terraform/OpenTofu, Pulumi, Helm, Ansible); a manual change in a console is repeated in code or reverted (`infra-not-in-code`). — `architecture/iac.md#code`
- <a id="iac-plan"></a>**W** An infrastructure change is applied from a reviewed plan, with remote state and a lock (`iac-plan-unreviewed`). — `architecture/iac.md#plan`
- <a id="cost"></a>**W** Every growth has a ceiling: autoscaling max, log and metric retention, TTL of preview environments and temporary resources (`cost-unbounded`). — `patterns/cost.md`

## Security

- <a id="ops-security"></a>**E** No secret in git, image layers, build args or CI logs; containers run as non-root without privileged mode; images and CI actions are pinned and scanned; CI tokens have the least permissions; TLS checks stay on; admin, metrics, health and debug ports are not public. — `security.md`
