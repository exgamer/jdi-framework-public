# Observability

How a running service is seen and who is woken up. What the service code emits (structured logs to stdout, request id, metrics without high cardinality, liveness and readiness endpoints, build version) — the server direction, slot `architecture` (`service`); here — collection, storage, dashboards, alerts and SLO. A tag's finding level — `review-tags.md`.

---

## <a id="signals"></a>Signals

A new service or route is visible on the first deploy (`telemetry-gap`). OpenTelemetry (SDK, Collector, OTLP) is the vendor-neutral default for traces, metrics and logs; the backend (Prometheus, Grafana stack, a cloud or SaaS tool) is the project's choice. Tool names below are examples.

- **Logs**: the platform collects stdout of every container (Fluent Bit, Vector, the cloud agent) into one store; fields are parsed as JSON, not as text; retention is set (`patterns/cost.md`). Access logs of the proxy — without query strings that carry tokens (`sensitive-data-in-logs`).
- **Metrics**: Prometheus scrape (annotations, `ServiceMonitor`/`PodMonitor`) or OpenTelemetry export; labels `service`, `env`, `version` come from the platform, not from code.
- **Traces**: OpenTelemetry SDK or auto-instrumentation; W3C `traceparent` passes through the proxy and every hop; sampling is set (head or tail) with its rate in config.
- **Correlation**: a log line carries `trace_id`; a dashboard links a spike to traces and logs of the same time.
- **Dashboards**: per service — RED (rate, errors, duration p50/p95/p99); per resource (node, DB, queue, pool) — USE (utilization, saturation, errors). Dashboards are code (JSON or a provisioning file in git), not hand-made only in the UI.
- **Deploy markers**: the pipeline marks each deploy (an annotation, an event) so a regression is matched to a version.

## <a id="health"></a>Health in the platform

- Readiness and liveness endpoints — from the service (slot `architecture` (`service`)); the probe setup — `patterns/kubernetes.md#probes`.
- Outside the cluster: an external uptime check of the public entry point (synthetic request), separate from in-cluster probes.
- Certificates, disk, backup age, queue lag — watched as metrics with alerts, not checked by hand.
- A shell job on a stock image (no SDK: a backup, a dump, a sync) reports by a last-success marker (a file, a pushed timestamp) plus a healthcheck or metric «age of last success» with an alert above its period.

## <a id="slo"></a>SLO

- A user-facing service has SLOs: an SLI (share of good requests: status not 5xx and latency under N ms), a target (99.9 % over 28–30 days) and an error budget.
- The SLO is written in the repository next to the service (an SLO file, Sloth/OpenSLO spec or recording rules).
- The error budget drives release pace: budget spent — reliability work before new risky releases (the team's decision, written in the README or runbook).

## <a id="alerts"></a>Alerts

- Page on **symptoms** users feel (error rate, latency, availability) — best as an SLO burn-rate alert (fast: 2 % of the budget in 1 h; slow: 5 % in 6 h); causes (CPU, a pod restart) — a dashboard or a ticket, not a page (`alert-not-actionable`).
- Each alert has: an owner (team), a severity (page / ticket), a `runbook_url` with the first steps, a `for:` duration against flapping.
- A new alert is tested: the expression fires on a known bad period or a unit test of rules (`promtool test rules`).
- No alert nobody acts on: an alert silenced for weeks is fixed or deleted.
- Alert rules are code in git (PrometheusRule, alert files), reviewed like code.

## <a id="runbook"></a>Runbook

- Per service: how to check health, find logs and traces, roll back (`patterns/release.md#rollback`), scale, rotate a secret, restore data (`patterns/backups.md`), whom to call.
- After an incident — a blameless review with actions as tasks; a missed signal becomes an alert or a dashboard panel.
