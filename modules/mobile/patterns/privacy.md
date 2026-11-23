# Analytics and privacy

Consent, tracking transparency, analytics events, store privacy declarations. A tag's finding level — `review-tags.md`; storing and sending personal data — `security.md`.

---

## <a id="consent"></a>Consent before tracking

- Analytics, attribution and ad SDKs that need consent by the target markets' law (GDPR, ePrivacy, local laws) are not initialized before consent (`tracking-without-consent`). Initialization happens after the user agrees, not at app start with a later opt-out.
- iOS: access to the advertising identifier (IDFA) and cross-app tracking — only after App Tracking Transparency authorization (`ATTrackingManager`), with a `NSUserTrackingUsageDescription`. Denied → no tracking by other means (device fingerprinting is forbidden by store policy).
- Android: advertising ID — only for its allowed purposes, reset and opt-out respected; apps for children — no advertising ID.
- The user can change consent later in settings; the change takes effect without reinstall.
- Which SDKs need consent and in which markets — decided by the project (legal); unknown — a question to the user.

## <a id="events"></a>Analytics events

- Events go through one project analytics module with named events and typed parameters, not vendor calls from screens (`mobile-analytics-direct-call`). A vendor swap or a consent change touches one place.
- Events carry no personal data: no email, phone, name, free-text input, exact location, tokens. The user id is a pseudonym (`pii-in-crash-report` — `security.md`).
- Screen and event names are stable; a rename breaks dashboards — agreed with the analytics owner.
- Logout resets the analytics user id (`architecture/lifecycle.md#session-reset`).

## <a id="declarations"></a>Store privacy declarations

- iOS privacy manifest (`PrivacyInfo.xcprivacy`): collected data types and required-reason APIs (file timestamps, `UserDefaults`, disk space, boot time) with reasons. Third-party SDKs bring their own manifests.
- App Store privacy labels and Google Play Data safety match what the app and its SDKs collect. A new data type or a new SDK — the declaration is updated in the same release.
- Account deletion — available in the app when account creation is (store requirement), and deletes server data.

## <a id="minimize"></a>Data minimization

- Collect only what the feature needs. Precise location, contacts, photos metadata — only with a feature reason (`patterns/permissions.md`).
- Strip EXIF location from uploaded photos unless the feature needs it (`patterns/media.md#capture`).
- The clipboard is read only on a user paste action; iOS shows a banner on every programmatic read.
