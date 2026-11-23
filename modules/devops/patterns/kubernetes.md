# Kubernetes and Helm

Workload manifests of any service. Security context and network policies — `security.md#runtime`, `security.md#network`; rollout strategies — `patterns/release.md`. A tag's finding level — `review-tags.md`.

---

## <a id="probes"></a>Probes

The endpoints are the service's (server direction, slot `architecture` (`service`)); here — how the platform uses them (`probe-misconfigured`):

- **readiness** — "can serve now": dependencies the request path needs; fails → the pod leaves the Service, no restart.
- **liveness** — "the process is stuck": checks only the process (an HTTP handler that answers without dependencies); a DB outage must not restart every pod.
- **startup** — for a slow start (migrations check, cache warm-up): `failureThreshold × periodSeconds` covers the worst start; liveness starts after it.
- Timeouts: `timeoutSeconds` above the endpoint's p99; `periodSeconds` 5–10; liveness `failureThreshold` 3+.
- A worker without HTTP — an exec probe on a heartbeat file or a small health port; not "no probe".

```yaml
# good
readinessProbe: { httpGet: { path: /ready, port: http }, periodSeconds: 5, failureThreshold: 3 }
livenessProbe:  { httpGet: { path: /health, port: http }, periodSeconds: 10, failureThreshold: 3 }
startupProbe:   { httpGet: { path: /health, port: http }, periodSeconds: 5, failureThreshold: 30 }
```

## <a id="resources"></a>Resources

- Every container: `requests.cpu`, `requests.memory`, `limits.memory` (`resources-unset`). A CPU limit — only by the team's choice (it throttles); memory limit = request for steady services.
- Values from measurement: p95 usage under load plus headroom; recheck after a big change. A copy from another service is not a measurement.
- The runtime sees the limit: `GOMEMLIMIT` / `GOMAXPROCS` (automaxprocs), JVM `-XX:MaxRAMPercentage`, Node `--max-old-space-size` below the memory limit.
- Namespace `LimitRange` and `ResourceQuota` keep defaults and a ceiling (`patterns/cost.md`).

## <a id="availability"></a>Availability

- Production: `replicas` ≥ 2 (or an HPA with `minReplicas` ≥ 2), `topologySpreadConstraints` or pod anti-affinity over nodes and zones (`availability-unplanned`).
- A `PodDisruptionBudget` (`maxUnavailable: 1` or `minAvailable`) so node drains do not take every replica.
- Rolling update: `maxUnavailable: 0`, `maxSurge: 1` (or 25 %) for a service under load.
- HPA on a metric that tracks load (CPU, requests per second, queue lag), with `maxReplicas` set.
- A singleton job (scheduler, consumer that must be alone) — leader election or a `CronJob` with `concurrencyPolicy: Forbid`, not `replicas: 1` hoping it stays one.

## <a id="termination"></a>Termination

- `terminationGracePeriodSeconds` > the service's drain timeout + `preStop` time (`termination-unplanned`).
- A `preStop` pause (5–10 s, `sleep` or the native `sleep` action) so endpoints and the load balancer stop sending traffic before `SIGTERM`.
- Long jobs and consumers: stop taking new work on `SIGTERM`, finish or hand back the current one (a message not acked returns to the queue).

## <a id="workloads"></a>Workload kinds

- Stateless service — `Deployment`; a stateful one — `StatefulSet` with a `volumeClaimTemplate` (a managed DB is preferred over a DB in the cluster).
- A one-off task per release (migrations) — a `Job` (Helm hook `pre-upgrade` or an Argo CD `PreSync` hook), `backoffLimit` small, `activeDeadlineSeconds` set (`patterns/release.md#migrations`).
- Scheduled — `CronJob` with `concurrencyPolicy`, `startingDeadlineSeconds`, `successfulJobsHistoryLimit`; its failure is alerted.
- Labels: `app.kubernetes.io/name`, `instance`, `version`, `component`, `part-of`, `managed-by` — the same on every object.

## <a id="helm"></a>Helm

- One chart per service (or a shared library chart for many similar services); values per environment — `values-<env>.yaml`, defaults safe for any environment.
- `values.schema.json` for the chart's inputs; a wrong value fails at render.
- The image by `image.repository` + `image.digest` (or the immutable SHA tag), set by CI.
- `helm upgrade --install --rollback-on-failure --wait --timeout` (Helm 4; Helm 3 — `--atomic`, a deprecated alias in Helm 4) — a failed release rolls back by itself.
- Checksum annotations on the pod template for ConfigMaps and Secrets (`architecture/environments.md#config`).
- Chart dependencies pinned in `Chart.lock`.
- No logic-heavy templates: a helper in `_helpers.tpl`, not copied blocks.

## <a id="check"></a>Check before apply

- `helm lint` and `helm template` with each environment's values; the output through `kubeconform -strict` (`manifest-not-checked`).
- A policy check (kube-linter, Polaris, Kyverno/OPA in CI) for probes, resources, security context.
- `kubectl diff` or `--dry-run=server` against a non-production cluster before a production change; GitOps — the tool's diff in the MR.
