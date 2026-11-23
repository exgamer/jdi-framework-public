# State and lifecycle

Where state lives and how it survives the app lifecycle. A tag's finding level — `review-tags.md`.

---

## <a id="where"></a>Where state lives

| Kind | Where | Survives |
|---|---|---|
| Screen UI state (scroll, tab, input text) | model + saved state (`SavedStateHandle`, `@SceneStorage`, `RestorationMixin`, nav state) | rotation, process death |
| Server data | local DB / query cache (`architecture/data.md#offline`) | restart |
| Session (tokens, user id) | secure storage + in-memory session object | restart, cleared at logout |
| User preferences | key-value store (DataStore, `UserDefaults`, `shared_preferences`) — no secrets | restart, cleared at logout if user-bound |
| App-wide transient (network state, foreground flag) | app-scope service | process lifetime |

- Narrowest scope, derived values computed — slot `patterns` (`code-client`), `#state`.

## <a id="process-death"></a>Process death and restoration

The OS kills a background app to free memory. The user returns and expects the same screen (`lifecycle-leak`).

- The back stack and the current screen are restored by the navigation library. The screen's model restores its arguments and input from saved state, then reloads data from the DB/network.
- Saved state holds ids and small input, not lists or bitmaps (Android — under ~500 KB in total, or `TransactionTooLargeException`).
- A form draft the user would lose (long text, a multi-step flow) — saved state or a draft in the DB.
- A singleton filled at login or on the first screen is empty after process death. Code that assumes it is filled crashes. Read it from storage or restart the flow.
- Check: Android — "Don't keep activities" or `adb shell am kill <package>` in background; iOS — stop the app from Xcode in background and relaunch with state restoration.

## <a id="config-change"></a>Rotation and configuration change

- Android recreates an activity on rotation, locale, dark mode, font scale, window resize (foldables, split screen). The model survives; the view does not.
- Do not lock orientation to hide a lifecycle bug. Tablets, foldables and desktop modes ignore the lock or need resizing.
- A running request is owned by the model scope, not the view. A rotation does not start it again.

## <a id="scopes"></a>Subscriptions and jobs

- A subscription, coroutine, `Task`, `Stream` listener, observer, timer — bound to the scope of its owner (`viewModelScope`, `lifecycleScope` + `repeatOnLifecycle`, SwiftUI `.task`, `dispose` in Flutter, effect cleanup in React Native). It is cancelled with the owner (`lifecycle-leak`).
- UI flows are collected only while the screen is at least started. A screen in the back stack does not keep collecting location or sensor updates.
- A strong reference cycle (closure captures `self`, listener holds an activity) — a leak. Use weak captures or scoped APIs.
- Leak check — LeakCanary (Android), Instruments Leaks / memory graph (iOS), DevTools memory (Flutter).

## <a id="background"></a>Foreground and background

- Going to background: pause video and sensors, save drafts, hide sensitive content (`security.md#measures`). No new long work starts.
- Returning to foreground: refresh stale data by the cache policy, re-check permissions (the user may have changed them in settings), re-check the session.
- Background work — only through the system scheduler (`WorkManager`, `BGTaskScheduler`, background fetch) with constraints (network, charging). No polling loops, no endless foreground services (`mobile-performance`).
- Android foreground service — only for user-visible ongoing work (navigation, call, playback, upload with a notification) and with its declared type.
- iOS gives about 30 s after going to background (`beginBackgroundTask`) — finish or schedule the rest.
- Work started in background must tolerate being killed: idempotent, resumable, state in storage.

## <a id="session-reset"></a>Session reset at logout

The rule — slot `patterns` (`code-client`), `#session-reset`; the app's list (`mobile-session-not-reset`):

- tokens and keys in Keychain/Keystore;
- local DB tables with user data, the outbox, query caches, image cache of private images, files in app storage;
- in-memory singletons and user-scope DI components;
- push token unregistered on the server (`patterns/push.md`), scheduled background jobs of the user cancelled;
- analytics user id reset (`patterns/privacy.md`).

iOS Keychain items survive app deletion: on first launch after install, clear Keychain items left from a previous install.
