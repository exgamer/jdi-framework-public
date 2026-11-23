# Releases

Versioning, signing, store review, staged rollout, crash reporting. A tag's finding level — `review-tags.md`.

---

## <a id="versioning"></a>Versioning

- User-visible version — semantic (`major.minor.patch`); build number (`versionCode`, `CFBundleVersion`) — strictly growing, set by CI, never by hand.
- One version name for iOS and Android of the same release when they ship together; the build numbers are separate.
- Each release is tagged in git; the crash reporter receives the version and the build.

## <a id="build"></a>Build and signing

- Release builds come only from CI from a tagged commit, with the same config every time (Fastlane, Gradle Play Publisher, Xcode Cloud, Codemagic or the project's equivalent): build, sign, upload, metadata.
- Signing in CI — automatic (App Store Connect API key, `match` or cloud signing); no developer's machine in the release path.
- Signing keys and store credentials — in the CI secret store; Android — Play App Signing with an upload key. Not in the repository (`secret-in-app-binary`).
- Release builds: not debuggable, logging of debug level off, test endpoints and debug menus off (`debuggable-release` — `security.md`).
- Obfuscation/shrinking mapping files and dSYMs / Flutter debug symbols are uploaded to the crash reporter for each build.

## <a id="store"></a>Store review

- Store policies are checked before the feature, not at submission: payments for digital goods through store billing where required, account deletion in the app, privacy labels / Data safety, permission justifications.
- Review needs a demo account and notes for features behind login or hardware; they stay current.
- Store policy changes (target API level, privacy manifest and SDK requirements, billing, account deletion) — checked each release against the current policy pages; a deadline in the next months — a task now.
- Plan for review time (hours to days); a hotfix also goes through review. Server-side flags fix faster than a release.

## <a id="rollout"></a>Staged rollout

- Release to a small share first (Play staged rollout 1–5–20–50–100%, App Store phased release), then widen by metrics (`release-unguarded`).
- Gates between stages: crash-free users (e.g. ≥ 99.5%), ANR rate, key funnel conversion, support tickets. A regression — halt the rollout.
- Internal and beta tracks (Play internal/closed testing, TestFlight) get every release candidate first.
- A rollback is not possible in stores: the fix is a new build with a higher number, or a remote flag (`patterns/updates.md#flags`).

## <a id="crashes"></a>Crash reporting and monitoring

- A crash reporter (Crashlytics, Sentry or the project's tool) catches native crashes, ANRs/hangs and, for Flutter and RN, uncaught Dart/JS errors.
- Non-fatal errors that matter (failed payment, sync stuck) are reported with context, not swallowed.
- Reports carry no personal data or tokens; the user id is a pseudonym (`pii-in-crash-report` — `security.md`).
- New crash clusters in a new release are triaged before widening the rollout.

## <a id="observability"></a>Observability

- Field metrics per release: crash-free users and sessions, ANR rate (Android vitals bad-behavior threshold ~0.47%), hang rate (iOS), cold start time, slow/frozen frames, app size (`patterns/performance.md`).
- Performance tracing — Sentry, Firebase Performance or OpenTelemetry mobile SDKs: spans for startup, screen load and key network calls, linked to backend traces by a trace header where the backend supports it.
- Budgets per release: crash-free users, ANR rate, cold start, download size; a breach is a release gate, not a later ticket (`release-unguarded`).
- Android — Baseline Profiles generated in CI for startup and main flows (`patterns/performance.md#startup`).

## <a id="notes"></a>Release notes

- Store release notes — per locale, user-facing; internal notes list flags, migrations, API dependencies and the minimum server version needed.
- A release that needs a server change ships after the server change is live (`patterns/updates.md#api-versions`).
