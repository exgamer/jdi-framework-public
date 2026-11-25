# Configuration

Any development — server, client, mobile app, CLI. Server specifics (the stack's startup failure form, the bootstrap module of the startup check) — slot `architecture` (`service`), «Config», «Startup config check». A finding's level with a tag — in the tag catalog (slot `review.tags`).

---

## <a id="source"></a>Where config comes from

- Config comes from the environment: env variables, or the platform's build or run settings (a client's build-time variables, a mobile build config). No config values or secrets hardcoded in the repository.
- The repository keeps an example env file (`.env.example` or the stack's equivalent) with every setting, up to date. A new setting — a line in the example file and in the README in the same change.
- The README table of settings says for each one whether it is read at build or at run time. Why: a build-time value changes only with a rebuild, not by the env of a running container.
- A client build has no secrets: everything in a client bundle or app package is public.

## <a id="fail-fast"></a>Checked at startup, fail fast

- Config is read and checked once at startup: type, range, required. A broken value — the app does not start, and the message names the setting and what is wrong (tag `config-missing-validation`).
- A required setting missing or empty — a startup failure, not a silent default (`?? ''`, `0`, `"localhost"`).
- Dynamic keys (`<PREFIX>_HOST_<id>`) are checked at startup the same way.
- Values are normalized when config is read (trailing `/`, URL scheme, units), not on every call.
- <a id="defaults"></a>A default only when it is safe in every environment (page size, poll interval). No default for a production-critical value: addresses, keys, limits of money, the environment name.

```
// bad: silent default, read on every call
url = env("PARTNER_URL") ?? ""
apiBase = env("API_BASE") || "https://dev.example.com"   // a lost variable sends production to the dev stand
// good: once at startup, checked, normalized
cfg.partnerURL = requireURL("PARTNER_URL")   // missing or not http(s) → start fails: "PARTNER_URL: required, absolute http(s) URL"
```

## <a id="one-place"></a>One place reads config

- One module reads and checks config; the rest get values as constructor or function arguments (the composition root — slot `architecture` (`modularity`), «Dependency direction — inward»). No env reads deep in business code or adapters. Why: a hidden read is missed by the startup check and by tests.
- An adapter gets its config (address, keys, timeouts) through the constructor; a required one missing or broken — fail, not a silent default (form — slot `conventions#adapter-config`).
- <a id="sdk-config"></a>A value the SDK or framework already loads (environment, log level, application name and version) — taken from it, not read again from env by own code (tag `sdk-reimplemented` or the stack's equivalent).
- <a id="adapter-settings"></a>**Operational settings** (page size, page limit, request concurrency, poll interval, batch size, retry attempts, cache size) — config fields with a safe default, not constants: they change per environment and load.

## <a id="env-check"></a>Startup environment check

- The shared config check at startup also covers: an allowlist of environment names, debug off outside local, no stub adapters in production (`external-calls.md#stub-adapter`). A violation — the app does not start. Server form — slot `architecture` (`service`), «Startup config check».

## <a id="feature-flags"></a>Feature flags

- A feature flag — only for new functionality; no switches in a refactor or a migration (`approaches/process/legacy-refactor.md`, «Contract: keep or follow the rules — always a question (O-19)»).
- Every flag has an owner and a removal date or condition, written next to its definition. After full rollout the flag and the old branch are deleted in a follow-up task (tag `feature-flag-debt`).
- A flag is read through config or one project flag client (a flag service — the same client), with a default that keeps the old behaviour and is used when the flag service or remote config is unavailable (offline, first launch). Rollout kinds and flag operations — slot `patterns` (`ops-release`); a mobile app's remote config — slot `patterns` (`mobile-updates`).
