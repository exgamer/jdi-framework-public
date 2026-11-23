# Testing

Unit, UI/instrumented, snapshot, end-to-end; device matrix. The rule — `checklist.md#mobile-tests`. UI autotest tooling — slot `test.ui`.

---

## <a id="pyramid"></a>What to test where

| Level | Covers | Runs on | Tools (examples) |
|---|---|---|---|
| Unit | models (state for each event), use cases, repositories with fake sources, mappers, validators, sync and conflict rules | JVM / host | JUnit + Turbine, XCTest / Swift Testing, `flutter test`, Jest |
| Integration | DB queries and migrations, API client against a mock server (MockWebServer, `URLProtocol` stub) | host or emulator | Room testing, GRDB/Core Data in-memory |
| UI / component | one screen with a fake model or fake repository: states, input, navigation events | emulator/simulator or host (Robolectric, Compose test, widget test) | Espresso/Compose test, XCUITest, widget tests, RNTL |
| Snapshot | layout of a screen in key states, dark theme, large text, RTL | host | Paparazzi/Roborazzi, swift-snapshot-testing, golden tests |
| End-to-end | key user paths on a real build against a test backend | emulator, device farm | Maestro, Detox, Appium, XCUITest |

- The model is tested through its public events and state, not private fields. Coroutines/async with a test dispatcher or clock; no `sleep`.
- Each screen state of `architecture/layers.md#screen-states` has a model test.
- Offline, outbox and conflict rules — unit tests with fake time and network (`architecture/data.md`).
- DB migrations — a test from each released schema (`patterns/updates.md#local-data`).
- Deep links — a test per route parser case, including bad input (`patterns/navigation.md#deep-links`).

## <a id="stable"></a>Stable UI tests

- Elements are found by test id or accessibility label, not by text that changes with locale or by view hierarchy position.
- No fixed waits: idling resources, `waitUntil`, Maestro/Detox synchronization.
- The network in UI tests is a mock server or a fake repository, not the real backend (except a separate end-to-end suite).
- Animations off on test devices.
- Accessibility checks run inside UI tests: Espresso `AccessibilityChecks.enable()`, `performAccessibilityAudit()` in XCUITest, Flutter `meetsGuideline` (`patterns/a11y.md#check`).
- A flaky test — slot `patterns` (`code-testing`), `#flaky`.

## <a id="matrix"></a>Device matrix

- Minimum: the lowest supported OS version and the latest; a small phone and a large phone; a tablet if supported.
- Add by the project's analytics: the top devices and OS versions of real users, a low-RAM device if users have them, a foldable if the design supports it.
- Settings that change behavior: dark theme, largest text, RTL locale, screen reader, low power mode, "don't keep activities".
- A device farm (Firebase Test Lab, BrowserStack, AWS Device Farm) for the end-to-end suite before release.

## <a id="manual"></a>Manual checks

What tests do not cover — in `done.md`: a pass on a device of the changed flow, offline and process death, VoiceOver/TalkBack, upgrade from the previous release with existing data.
