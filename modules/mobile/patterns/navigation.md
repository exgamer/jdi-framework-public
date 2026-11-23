# Navigation and deep links

Screens, back stack, deep links, universal links / App Links. A tag's finding level — `review-tags.md`; link security — `security.md#measures`.

---

## <a id="graph"></a>Navigation structure

- One navigation mechanism per app (Navigation Compose, `NavigationStack`/coordinators, `go_router`, React Navigation). Screens do not create other screens directly.
- A route has typed arguments: ids and small values, not whole objects. The target screen loads the object by id (it survives process death and stays fresh).
- Back behaves per platform: Android system back and predictive back gesture, iOS swipe back. A screen that intercepts back (unsaved changes) asks once, then lets the user leave (`platform-guidelines-ignored`).
- Tabs keep their own back stack. Re-selecting the current tab scrolls to top or pops to root — per platform convention.
- Modal flows (onboarding, checkout, login) — a nested graph that finishes with a result, not a chain the user can back into after finishing.

## <a id="deep-links"></a>Deep links

Kinds: custom scheme (`myapp://orders/42`), universal links (iOS) and App Links (Android) on an `https://` domain, push payload links, links from widgets and shortcuts.

- Prefer verified `https` links (universal links, App Links with `autoVerify`) over a custom scheme. A custom scheme can be claimed by another app (`auth-callback-hijackable` — `security.md`).
- The domain files are served and kept current: `apple-app-site-association`, `assetlinks.json` (with the release signing certificate fingerprint).
- All link entry points (link, push, widget, shortcut) go through **one router** that parses the URL into a typed route.
- Link parameters are external input: parse type and range, unknown path → home with a notice, not a crash (`deeplink-param-unvalidated` — `security.md`).
- A protected screen via a link: no session → login, then continue to the target. The server still checks access to the object.
- A link opens the target with a sensible back stack (home → list → item), not a single screen with nowhere to go back.
- Cold start, warm start and in-app links all work. Test each (`adb shell am start -d <url>`, `xcrun simctl openurl booted <url>`).
- A link to content the app version does not know → open the web fallback or ask to update, not an empty screen.

```text
bad:  myapp://pay?amount=100&to=123  → payment screen confirms immediately
good: link opens the payment form prefilled; the user confirms; the server validates amount and recipient
```

## <a id="results"></a>Results between screens

- A screen returns a result through the navigation API (`savedStateHandle` result, a callback in a coordinator, `Navigator.pop(result)`), not through a global mutable variable.
- A result survives process death of the caller: the caller reads it from saved state, not from a captured closure.

## <a id="web-content"></a>Opening web content

- Your own web pages that need the session — open in an in-app WebView only with the rules of `security.md#measures` (WebView). Third-party pages — Custom Tabs / `SFSafariViewController` / the system browser, never a WebView with your session.
- OAuth and SSO login — the system auth session (`ASWebAuthenticationSession`, Custom Tabs) with PKCE, not a WebView (`auth-callback-hijackable`).
