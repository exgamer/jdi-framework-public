# mobile

Direction module "mobile app" (`kind: "direction"`, `core/modules.md`, «Direction module»): common practice for iOS, Android and cross-platform (Flutter, React Native, KMP), independent of the stack. Stands on `software` (`requires`); stacks (Swift, Kotlin, Flutter, React Native) — later, for a real project, and add their form (slots `structure`, `conventions`, example). Chain — `/jdi` (slot `chain` not filled).

- Attaching: the line `{"name": "mobile", "source": "{DF}/modules/mobile"}` in the project's `.jdi/modules.json`.
- `checklist.md` — one-line rules (slot `checklist`), `review-tags.md` — tags (slot `review.tags`), `security.md` — app threats by OWASP MASVS, tags and measures (slot `security`), `done.md` — "done" for a screen (slot `ui.done`, declared in `software`).
- `architecture/` (slot `architecture`, keys `mobile-*`): `layers.md` — layers, unidirectional flow, declarative UI, concurrency, feature modules, DI, screen states; `data.md` — one API client, timeouts and retries, token refresh, offline-first, outbox, conflicts; `lifecycle.md` — where state lives, process death, configuration change, scopes, background, session reset.
- `patterns/` (slot `patterns`, keys `mobile-*`, read by task topic): `navigation` (deep links, universal links / App Links), `push`, `permissions`, `forms`, `lists`, `media`, `performance` (startup, jank, memory, battery, size), `adaptive` (edge-to-edge, predictive back, themes, large screens), `a11y`, `i18n`, `updates` (old versions, forced update, flags), `release` (CI, rollout, crash reporting, observability), `testing`, `privacy` (consent, ATT, privacy declarations).
- `lint/greps.json` — line rules (slot `lint`): app secrets, cleartext traffic and disabled certificate checks, `http://` URLs, tokens in plain storage and in logs, exported components, debuggable manifest, unsafe WebView settings and JS bridges, backup without exclusion rules.
- UI autotests — slot `test.ui` (module of kind `test`).
