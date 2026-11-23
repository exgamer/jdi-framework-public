# Resources and cost

Every growth has a ceiling and an owner. Requests and limits of a container — `patterns/kubernetes.md#resources`. A tag's finding level — `review-tags.md`.

---

## <a id="ceilings"></a>Ceilings

- Autoscaling (HPA, cluster autoscaler, serverless concurrency) — with a `max` set from the budget and the load test (`cost-unbounded`).
- Namespace `ResourceQuota` and `LimitRange` — a ceiling for a team or environment and defaults for containers without values.
- Logs, metrics, traces — retention set per environment (production longer, dev short); debug log level off in production; trace sampling below 100 % under real load.
- Preview environments, CI caches, artifacts, temporary buckets and test clusters — a TTL or a cleanup job (`expire_in` in GitLab, `retention-days` in GitHub Actions, a lifecycle rule).
- Registry cleanup policy for untagged and old branch images; release images kept per the rollback window.
- Object storage — lifecycle rules (move to a cold class, expire old versions).

## <a id="sizing"></a>Sizing

- Sizes from measurement: requests near p95 use; an idle service scaled down outside working hours in non-production (a schedule or scale to zero).
- Staging is production-like in shape, smaller in size: fewer replicas, smaller DB class.
- A new managed resource (DB, cache, queue, cluster) — its monthly cost estimate in the MR or design, by the provider's calculator.

## <a id="visibility"></a>Visibility

- Every resource has the tags `service`, `env`, `owner` (`architecture/iac.md#layout`); cost is reported per service and environment.
- A budget alert per account or project at 80 % and 100 % of the month's budget.
- Egress and cross-zone traffic are watched: chatty services in one zone, a CDN for public static.
