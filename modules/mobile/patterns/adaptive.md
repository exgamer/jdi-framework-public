# Platform look and adaptive layout

Edge-to-edge, insets, system back, dark theme, large screens and foldables. The rule — `checklist.md#platform-guidelines`; tag — `platform-guidelines-ignored`. Text size and contrast — `patterns/a11y.md`.

---

## <a id="edge-to-edge"></a>Edge-to-edge and insets

- Content draws behind the system bars (edge-to-edge is the default from Android 15 with target SDK 35; iOS always). Interactive content stays inside the safe area / window insets.
- Apply insets per component: lists scroll under the bars with content padding; bottom buttons sit above the navigation bar and the keyboard (`WindowInsets`, `safeAreaInset`, `SafeArea`, `react-native-safe-area-context`).
- Display cutouts and rounded corners do not hide content in landscape.

## <a id="back"></a>System back

- Android predictive back: the app opts in (`enableOnBackInvokedCallback`) and uses `OnBackPressedDispatcher`/`BackHandler`, not the deprecated `onBackPressed`. A custom back handler is active only while it will consume back.
- iOS: the edge swipe back works on pushed screens; do not disable it without a reason (an unsaved form asks instead).

## <a id="themes"></a>Themes

- Light and dark themes from semantic color tokens; no hardcoded colors. Images and icons have dark variants where needed.
- Android dynamic color (Material You) — if the design system uses it; brand colors stay fixed where the design requires.
- The app follows the system theme by default; an in-app override is stored per device.

## <a id="large-screens"></a>Large screens and foldables

- Layout adapts by window size class (compact, medium, expanded), not by device type or by "is tablet": split screen, freeform windows, Stage Manager and foldables change the window at runtime.
- Expanded width — list-detail or a navigation rail instead of a stretched phone layout; text lines stay readable (max width).
- Folding, unfolding, resizing and rotation keep state (`architecture/lifecycle.md#config-change`). Android 16 ignores orientation and resizability locks on large screens for target SDK 36.
- Keyboard, mouse and stylus input work on main flows of tablet apps (focus, hover, shortcuts, context menus).
- Whether tablets and foldables are supported — decided per project; the store listing and `done.md` match it.

## <a id="mockup"></a>Building from a mockup

A task's approved mockups — `docs/tasks/<key>/design/` (`ux.md`, `ui.md` beside them: states, content, tokens, components). Tokens go into the app's theme first (colors, type scale, spacing — one source for both platforms where the project shares it); screens use the theme, not values from the mockup. What the mockup does not show (a platform pattern, a font scale, a safe area, landscape) — the platform's conventions and this file, or a question; never an invented layout.
