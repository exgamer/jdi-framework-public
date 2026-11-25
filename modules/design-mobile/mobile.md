# Mobile app design practices

What the UX and UI designers (`jdi-ux`, `jdi-ui`) add for a mobile app to the shared practices of the `design` module (slots `design.ux`, `design.visual`), and the reviewer checks (slot `design.surface`). A finding's level — the `design` module's tags (slot `design.tags`). Building the screens — the `mobile` direction (slot `patterns`: `mobile-adaptive`, `mobile-a11y`).

---

## <a id="platforms"></a>Platforms (mobile apps)

- iOS — Human Interface Guidelines, Android — Material 3: native navigation (tab bar and back on iOS, the system back and top app bar on Android), native controls where users expect them; one brand across both, not one platform's look forced on the other.
- Font scaling: iOS Dynamic Type and Android font scale up to the largest accessibility sizes — layouts wrap and scroll, nothing truncates silently; sizes in `pt`/`sp` from the type tokens.
- Safe areas and insets: content clear of the notch, the home indicator and system bars; edge-to-edge backgrounds.
- Targets: 44×44 pt on iOS, 48×48 dp on Android; spacing between targets ≥ 8.
- Dark mode, reduced motion, bold text and increased contrast settings of the system — followed.
