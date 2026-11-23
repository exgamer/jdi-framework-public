# Direction mobile checklist

One-line hard rules of any mobile app (iOS, Android, cross-platform), not outside a device. Layer — after checklist `software` (modules, boundaries, dependencies inward), before the stack. How to read it and marks **E**/**W**/**I** — `core/checklist.md`, intro. Details — slot `architecture` (`mobile-layers`, `mobile-data`, `mobile-lifecycle`) and slot `patterns` (`mobile-*`); security measures — `security.md`.

## Architecture and data flow

- <a id="clean-mvvm"></a>**E** Layers: view (screen) → ViewModel/MVI model → use cases and repositories → sources (network, DB, platform); the screen has no business rules or requests, the ViewModel does not know the UI framework and `Context`/`UIView` (`logic-in-view`). — `architecture/layers.md#layers`
- <a id="udf"></a>**E** Unidirectional flow: the screen sends events, the model emits one immutable screen state; only the model changes state; one-off effects — a separate channel, not a state flag; components get hoisted state (`state-mutated-outside-flow`). — `architecture/layers.md#udf`, `architecture/layers.md#declarative-ui`
- <a id="concurrency"></a>**E** Structured concurrency: every coroutine/`Task`/stream has an owner scope tied to the lifecycle; no `GlobalScope`, detached tasks or raw threads; cancellation is not swallowed (`lifecycle-leak`). — `architecture/layers.md#concurrency`
- <a id="di"></a>**W** Dependencies — through the constructor or the DI container, scoped by lifetime; no global singleton reached directly inside models and repositories (`hidden-dependency`); global state and container lookups — software [#global-state](../software/checklist.md#global-state), [#deps-inward](../software/checklist.md#deps-inward); features do not import each other (`domain-module-cross-import` — `software`). — `architecture/layers.md#di`
- <a id="api-client"></a>**E** Every request — via one API client with one single-flight token refresh (slot `patterns` (`code-client`), `#api-client`, `#auth-refresh`) and the app version header; unknown enum values and extra fields do not crash (`mobile-api-client-bypassed`). — `architecture/data.md#api-client`
- <a id="matches-mockup"></a>**W** A screen of the task matches its approved mockup (`docs/tasks/<key>/design/`, when the task has one): states, copy, tokens, components; a deviation — a question, not a choice (`mockup-deviation`). — `patterns/adaptive.md#mockup`
- <a id="offline"></a>**W** Offline: one source of truth (local DB), the network updates it; offline behavior and the change queue — slot `patterns` (`code-client`), `#offline-queue` (`offline-unhandled`). — `architecture/data.md#offline`
- <a id="sync-conflicts"></a>**E** Sync: an edit conflict (device and server, two devices) is resolved by an explicit rule — version, server time, merge or asking the user, not silent overwrite (`sync-conflict-unhandled`). — `architecture/data.md#conflicts`
- <a id="lifecycle"></a>**E** Lifecycle: subscriptions, coroutines, observers — scoped to the screen or model and released with them; state survives rotation and process death (saved state, restoration) (`lifecycle-leak`). — `architecture/lifecycle.md#process-death`
- <a id="session-reset"></a>**E** Session reset (slot `patterns` (`code-client`), `#session-reset`): logout and a forced logout clear tokens, user DB and caches, the outbox, user-scope singletons, and unregister the push token (`mobile-session-not-reset`). — `architecture/lifecycle.md#session-reset`
- <a id="screen-states"></a>**W** A screen with data has loading, empty, error, no network, no permission states (`missing-screen-states`). — `architecture/layers.md#screen-states`

## Navigation, permissions, network

- <a id="deep-links"></a>**E** Navigation and deep links: incoming link, push and intent parameters are checked as external input (type, range, ownership); a protected screen via a link — after login. — `security.md`, `patterns/navigation.md#deep-links`
- <a id="permissions"></a>**W** A permission — when needed, with an explanation before the system dialog; refusal — a working path without the feature, not a dead end (`permission-upfront`). — `patterns/permissions.md`
- <a id="network"></a>**W** Network: a screen's request is cancelled when its scope ends (`network-not-cancelled`); timeout and retries — software [#external-call](../software/checklist.md#external-call); pinning — by risk (money, personal data). — `architecture/data.md#timeouts`
- <a id="push"></a>**W** Push: token registered after login and on every change, unregistered at logout; payload — ids and a link, no personal data; a tap goes through the deep-link router in all app states (`push-handling-broken`). — `patterns/push.md`
- <a id="forms"></a>**W** Forms: input type and keyboard per field, autofill hints, the field visible above the keyboard, submit locked while sending, server errors at fields (`mobile-form-input`). — `patterns/forms.md`

## Performance, accessibility, platform

- <a id="main-thread"></a>**E** Main thread — UI only: disk, network, JSON parsing, heavy computation — in the background (`main-thread-blocking`). — `patterns/performance.md#jank`
- <a id="startup"></a>**W** Startup: nothing but the first screen's needs before the first frame; SDKs — lazy; cold start regression over ~10% — a finding (`startup-blocking`). — `patterns/performance.md#startup`
- <a id="perf-battery"></a>**W** Background work — via the system scheduler with constraints, no polling loops; a new dependency — with its size cost (`mobile-performance`). — `patterns/performance.md#battery`
- <a id="lists"></a>**W** A long list — lazy with stable item keys and paging; a row does no I/O or heavy work (`mobile-list-performance`). — `patterns/lists.md`
- <a id="media"></a>**W** Images — decoded at view size with a cache; uploads — compressed, in a background job with retry (`mobile-media-unbounded`). — `patterns/media.md`
- <a id="mobile-a11y"></a>**E** Accessibility: system font size without clipping, screen reader labels (VoiceOver, TalkBack) on interactive elements and images, touch target at least 44 pt / 48 dp, contrast AA (`mobile-a11y-violation`). — `patterns/a11y.md`
- <a id="mobile-i18n"></a>**E** Strings — localization resources in all project locales; dates, numbers, currencies — via the locale formatter (slot `patterns` (`code-client`), `#i18n`); long strings and RTL do not break the layout (`mobile-i18n-missing`). — `patterns/i18n.md`
- <a id="platform-guidelines"></a>**W** A screen — per platform guidelines (Human Interface Guidelines, Material Design): back navigation and predictive back, system gestures, edge-to-edge with insets, dark theme; layout by window size class where large screens are supported (`platform-guidelines-ignored`). — `patterns/adaptive.md`
- <a id="api-compat"></a>**E** Updates: old app versions live long — an API change is backward compatible or versioned; a forced update — via a minimum-version mechanism, not by breakage; local data migrates from every released schema (`old-client-broken`). — `patterns/updates.md`

## Security, privacy, release

- <a id="mobile-security"></a>**E** Tokens and personal data — in Keychain/Keystore, not in prefs, `UserDefaults` or files; no secrets in the build; traffic — TLS only with certificate validation. — `security.md`
- <a id="mobile-webview"></a>**E** WebView — own `https` origins from an allowlist, no file access from file URLs, a JS bridge only for own origins; OAuth — system auth session with PKCE, not a WebView. — `security.md#webview`
- <a id="crash-reports"></a>**E** Crash reports and analytics — without personal data and tokens. — `security.md`
- <a id="consent"></a>**E** Tracking and analytics SDKs that need consent start after consent; IDFA — after App Tracking Transparency; events — via one analytics module; store privacy declarations match the data (`tracking-without-consent`). — `patterns/privacy.md`
- <a id="release"></a>**W** A release — from CI, staged rollout with crash-free and ANR gates, risky features behind a remote flag with a kill switch (`release-unguarded`). — `patterns/release.md`

## Tests and "done"

- <a id="mobile-tests"></a>**W** Model and use cases — unit tests, a screen — a UI test (slot `test.ui`), the key path — on a real device or an emulator with the minimum OS version. — `patterns/testing.md`
- <a id="mobile-done"></a>**W** "Done" — per `done.md`: platforms, OS versions, screen sizes, offline verified; without a device — "not verified on device" in the result (`not-verified-on-device`).
