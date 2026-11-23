# App updates and old versions

Released versions stay on devices for months and years. The server and the app plan for it. The rule — `checklist.md#api-compat`; tag — `old-client-broken`. Contract changes in general — `software` (slot `architecture` (`contracts`)).

---

## <a id="api-versions"></a>API for old versions

- Every API change is backward compatible for all supported app versions, or is a new API version (`old-client-broken`):
  - add fields, do not rename or remove them;
  - a new enum value — only if old apps handle unknown values (`architecture/data.md#api-client`), otherwise behind the version;
  - a new required request field — no; make it optional with a server default;
  - a changed meaning of a field — a new field.
- The server knows the app version of each request (header from the API client) and logs it. Usage per version decides when old support ends.
- The design lists which released app versions call the changed endpoint. Unknown — a question to the user (old versions count as consumers).
- Server-driven content (feature lists, layouts, remote config) — values old apps understand, or keyed by app version.
- Between two runs of the system audit, a route that a client component called and that is now gone or newly requires credentials — `old-client-broken` on the route's side (`tools/map/system.py delta`). It sees the clients that have a project map part; a mobile stack without one — read by the audit agent.

## <a id="forced-update"></a>Minimum version and forced update

- The app checks a minimum supported version from the server (remote config or a version endpoint) at start and on return to foreground.
- Below minimum → a blocking screen with a store link; below recommended → a dismissible prompt. Android — Play In-App Updates (immediate for forced, flexible for soft); iOS — a store link or `SKStoreProductViewController`.
- The check endpoint itself never changes its shape: the oldest app must read it.
- The server also answers an unsupported version with a clear error code (e.g. 426), which the app maps to the update screen. A crash or a generic error is not a forced update.
- A forced update is a last resort: raise the minimum only after the new version is live in stores and adoption is checked.

## <a id="local-data"></a>Local data across versions

- Local DB, preferences and cached files migrate forward from every released schema (`architecture/data.md#offline`). A test opens a DB of each old schema and runs the migration.
- An unsent outbox survives the update.
- Downgrade is not supported by stores; a beta tester going back reinstalls. Do not design for it unless the project needs it.

## <a id="flags"></a>Remote config and feature flags

Flag rules (owner, end date, safe default, removal after full rollout) — slot `patterns` (`code-config`), `#feature-flags`. Here — the app form.

- Remote config (Firebase Remote Config, the project's flag service) — fetched with a cache and defaults bundled in the app.
- Risky or server-dependent features ship behind a remote flag.
- A flag can be targeted by app version, platform, country, percentage.
- A kill switch exists for features that touch money, auth or third-party SDKs: the team can turn them off without a release.
