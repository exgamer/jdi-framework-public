# Performance

Startup, smooth UI, memory, battery, network use, app size. A tag's finding level — `review-tags.md`. A performance change — measured before and after on a release build of a mid-range device, not a debug build or a flagship.

---

## <a id="startup"></a>Startup

- Budget: cold start to the first useful frame — under ~2 s on a mid-range device; warm start — under ~1 s. A regression over ~10% against the previous release — a finding (`startup-blocking`).
- `Application.onCreate`, `AppDelegate`, `main()` — only what the first screen needs. SDKs (analytics, ads, chat, maps) — initialized lazily or after the first frame (App Startup, `Task` after launch).
- No network or disk waits before the first frame. Show cached content or a skeleton, then refresh.
- Android: Baseline Profiles for the startup path, a splash via the SplashScreen API, not a separate splash activity with a delay. iOS: fewer dynamic frameworks, no heavy `+load`/static initializers.
- Measure: Macrobenchmark / `adb shell am start -W`, Xcode Organizer launch metrics / `XCTApplicationLaunchMetric`, Flutter `--trace-startup`.

## <a id="jank"></a>Smooth UI

- The main thread does UI only. Disk, network, JSON parsing, image decoding, DB queries, crypto — in background (`main-thread-blocking`).
- Frame budget — 16 ms at 60 Hz, 8 ms at 120 Hz. Slow and frozen frames (>700 ms) are tracked in release (Android vitals, MetricKit, Firebase Performance).
- Android StrictMode in debug builds flags disk and network on the main thread. iOS Main Thread Checker and hang detection — on in debug.
- Recomposition/rebuild scope is small: state read close to where it is used; lists — `patterns/lists.md`.
- Animations use the platform animation system, not timers that change layout each tick.
- ANR (Android, main thread blocked ~5 s) and watchdog kills (iOS) — treated as crashes.

## <a id="memory"></a>Memory

- Images — decoded at view size (`patterns/media.md#images`). Bitmaps and large buffers are released with their screen.
- No leaks of screens through long-lived references (`architecture/lifecycle.md#scopes`).
- Respond to memory warnings (`onTrimMemory`, `didReceiveMemoryWarning`): drop memory caches.
- Low-RAM devices exist in the target market — test on one if the analytics show them.

## <a id="battery"></a>Battery and data

- No polling loops. Updates come by push, by a socket while the screen is visible, or by a scheduled job with constraints (`architecture/lifecycle.md#background`).
- Location: the lowest accuracy and frequency the feature needs; stop updates when not needed. Geofences and significant-change APIs over continuous GPS.
- Wake locks — none or bounded with a timeout. Exact alarms — only where the platform allows.
- Batch network calls; compress requests and responses (gzip/br); cache with HTTP caching headers. Large downloads — on unmetered network or with the user's consent.
- Background usage is visible to the user (battery settings, store vitals). Excess background work gets the app restricted.

## <a id="size"></a>App size

- Release builds shrink and optimize code (R8/ProGuard with rules, Swift `-Osize` where suitable, Flutter `--split-debug-info`, Hermes for React Native).
- Android App Bundle and iOS app thinning deliver per-device resources. Vector images where possible.
- A new dependency — with a reason: what it adds to the size and the method count. A heavy SDK for one small feature — a question (`mobile-performance`).
- Large assets (ML models, videos, offline maps) — downloaded on demand (Play Asset Delivery, On-Demand Resources), not in the binary.
- Track size per release; a jump over ~10% — explained in the release notes.

## <a id="measure"></a>How to check

- Profilers: Android Studio Profiler, Perfetto, Macrobenchmark; Xcode Instruments (Time Profiler, Allocations, Leaks, Energy); Flutter DevTools; React Native perf monitor and Flipper/Hermes profiler.
- Field data: Android vitals, Xcode Organizer, MetricKit, Firebase Performance or the project's APM.
- A claim "faster" in a result — with numbers before and after and the device.
