# Service requirements

What every service must have — laid down at creation (scaffold — a wave 0 task, `skills/jdi-architect/SKILL.md` item 10) and kept: developer and reviewer read this file when a task touches the startup point, config, composition, middleware, logging, metrics, healthcheck or Dockerfile. An element missing in a new service or removed by the task — `service-baseline-missing`; in an existing service the task does not touch in these places — not a task finding (one line in the result). Form — components (`core/style.md`, «Technical mechanics — as a component»): with an SDK — its core, without — the language module's slot `structure` and the reference example. Mandatory in the organization's service (which error tracker, container etc.) — slot `org.service`.

---

- **Config** — from env, checked at startup, fail fast, one place reads it — slot `patterns` (`code-config`). Server form of the failure: Go — error/`panic` at init, the only place it is allowed; PHP — own subclass of `InvalidConfigurationAppException` with 500 in the provider/adapter constructor (slot `sdk.topics`, topic `exceptions`).
- **Logs** — to stdout; fields and levels — slot `patterns` (`code-logging`); plus request info (method, route, status, duration).
- **End-to-end request id** (the correlation id of slot `patterns` (`code-logging`), `#request-id`) — the incoming one is taken from a header (`X-Request-ID`) only by format and length (an id alphabet, e.g. `^[A-Za-z0-9._:/+=-]{1,128}$`; it goes into logs, responses and outgoing calls — garbage, line breaks or a megabyte from the client must not), otherwise generated, put into the context, passed to outgoing HTTP requests and broker messages, and returned in a response header.
- **Shutdown without losing work** — on a signal the service stops accepting new requests and messages, waits for current and background jobs with a timeout, then closes pools; the incoming server has its own timeouts (headers, read, write, idle).
- **Pools and resource limits** — the DB pool has max connections, idle and connection lifetime set, background work — a concurrency limit; values from config.
- **Retries** of outgoing calls — slot `patterns` (`code-external-calls`), `#retries`; delivery retries of consumers and outbox — `patterns/async.md`, `patterns/outbox.md`.
- **Build version** — version and commit are logged at startup and returned by the healthcheck.
- **Response headers** — `Content-Type` with type and charset, `X-Content-Type-Options: nosniff`; no server or framework version headers (`internal-details-leak`). CORS — allowlist of origins only (`cors-misconfigured`, `approaches/process/security.md`).
- **Errors** — centralized tracking (which tracker — slot `org.service`). A console command or cron failure also goes to the tracker, not only to the command output (tag `console-failure-not-reported`). Go — `errorreporter`, PHP — `ExceptionHandler::report()` (slot `conventions`, `#error-reported`).
- **Metrics** — request count, latency, errors, status distribution; no personal data, secrets or values of uncontrolled cardinality: labels only from enums, never strings from the DB or the request (tag `unbounded-metric-labels`). A business metric of short-lived processes (a CronJob) — computed from the DB by a collector at scrape time, not pushed from the process that exits.
- **Startup config check** — one bootstrap module checks the shared config at start (what it checks — slot `patterns` (`code-config`), `#env-check`); a violation — the service does not start.
- **Healthcheck** — liveness (service alive) and readiness (DB, brokers, mandatory resources available).
- **API docs** — auto-generated (Swagger).
- **Code style and static analysis** — tools and commands to run them exist.
- **README** — purpose, area of responsibility, API docs link, contacts, local run, deploy.
- **Tests** — critical business flows are covered.
