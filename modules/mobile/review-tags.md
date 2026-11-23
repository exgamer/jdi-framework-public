# Direction mobile tag catalog

Tags of any mobile app. Layer — after catalog `software`, before the stack; level rules and shared tags — core catalog (`approaches/process/review-tags.md`); a finding's level lives only in catalogs (O-24). Security tags — `security.md`, «Security tag catalog».

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `logic-in-view` | [ERROR] | A business rule or request in the screen; the ViewModel knows the UI framework | `checklist.md#clean-mvvm` |
| `state-mutated-outside-flow` | [ERROR] | Screen state changed bypassing the model, state not single or mutable; a one-off effect kept as a state flag | `checklist.md#udf` |
| `mockup-deviation` | [WARNING] | A screen differs from the task's approved mockup (a state, copy, token or component) without a recorded decision | `checklist.md#matches-mockup` |
| `hidden-dependency` | [WARNING] | A global singleton reached directly inside a model or repository instead of an injected dependency; a scope wider than the lifetime; a service locator call — [ERROR] `di-resolve-in-business-code`, a singleton with state — [ERROR] `global-mutable-state` (catalog `software`) | `checklist.md#di` |
| `mobile-api-client-bypassed` | [ERROR] | A request past the project's API client; a second 401 handler or parallel token refreshes; an unknown enum value or extra field crashes the app | `checklist.md#api-client` |
| `offline-unhandled` | [WARNING] | No source of truth, change queue or offline behavior | `checklist.md#offline` |
| `sync-conflict-unhandled` | [ERROR] | An edit conflict is resolved by silent overwrite | `checklist.md#sync-conflicts` |
| `lifecycle-leak` | [ERROR] | A subscription or job outlives the screen (`GlobalScope`, a detached task, a swallowed cancellation); state is lost on rotation or process death | `checklist.md#lifecycle` |
| `mobile-session-not-reset` | [ERROR] | Tokens, user DB, caches, outbox or user-scope objects survive logout; the push token stays bound to the old user | `checklist.md#session-reset` |
| `missing-screen-states` | [WARNING] | No loading, empty, error, "no network" or "no permission" state | `checklist.md#screen-states` |
| `permission-upfront` | [WARNING] | A permission requested in advance or without explanation; refusal — a dead end | `checklist.md#permissions` |
| `network-not-cancelled` | [WARNING] | A screen's request is not cancelled when its scope ends (screen closed, query changed); no timeout or a retry of a non-idempotent request — [ERROR] `external-call-without-timeout` (catalog `software`) | `checklist.md#network` |
| `push-handling-broken` | [WARNING] | Push token not re-registered on change or not unregistered at logout; personal data in the payload; a tap bypasses the deep-link router or fails in a cold start | `checklist.md#push` |
| `mobile-form-input` | [WARNING] | A field without a matching input type or autofill hint, hidden by the keyboard; submit not locked while sending; server errors not at fields | `checklist.md#forms` |
| `main-thread-blocking` | [ERROR] | Disk, network or heavy computation on the main thread | `checklist.md#main-thread` |
| `startup-blocking` | [WARNING] | Work before the first frame that the first screen does not need; an SDK initialized eagerly; a cold start regression over ~10% | `checklist.md#startup` |
| `mobile-performance` | [WARNING] | Constant background polling, background work outside the system scheduler, a heavy dependency without a size reason | `checklist.md#perf-battery` |
| `mobile-list-performance` | [WARNING] | A long list rendered whole, item keys by index, I/O or heavy work in a row, no paging | `checklist.md#lists` |
| `mobile-media-unbounded` | [WARNING] | An image decoded at full size or without a cache; an upload without compression, background job or retry | `checklist.md#media` |
| `mobile-a11y-violation` | [ERROR] | No screen reader label, font does not scale, touch target below 44 pt / 48 dp, contrast below AA | `checklist.md#mobile-a11y` |
| `mobile-i18n-missing` | [ERROR] | A string as a literal or missing in some locales; a date or number without a formatter | `checklist.md#mobile-i18n` |
| `platform-guidelines-ignored` | [WARNING] | A screen against platform guidelines: back navigation or predictive back, system gestures, content under system bars, dark theme; a fixed phone layout on large screens the project supports | `checklist.md#platform-guidelines` |
| `old-client-broken` | [ERROR] | An API or data change breaks released app versions | `checklist.md#api-compat` |
| `tracking-without-consent` | [ERROR] | A tracking or analytics SDK starts before the consent the market requires; IDFA without App Tracking Transparency; the store privacy declaration does not match the collected data | `checklist.md#consent` |
| `mobile-analytics-direct-call` | [WARNING] | A vendor analytics call in a screen instead of the project's analytics module; personal data in an event | `patterns/privacy.md#events` |
| `release-unguarded` | [WARNING] | A release without staged rollout gates; a risky feature without a remote flag or kill switch; a build not from CI | `checklist.md#release` |
| `not-verified-on-device` | [WARNING] | "Done" without a check per `done.md` and without the mark "not verified on device" | `checklist.md#mobile-done`, `done.md` |
