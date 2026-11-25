# Web design practices

What the UX and UI designers (`jdi-ux`, `jdi-ui`) add for a web interface to the shared practices of the `design` module (slots `design.ux`, `design.visual`), and the reviewer checks (slot `design.surface`). A finding's level — the `design` module's tags (slot `design.tags`).

---

## <a id="layout"></a>Layout

- Layout: mobile first; breakpoints from tokens; a column grid for pages, container queries for components that live in different widths; content reflows at 320 CSS px wide without horizontal scrolling, except data tables and maps (WCAG 1.4.10).

## <a id="targets"></a>Target sizes

- Targets at least 24×24 px (WCAG 2.5.8), 44×44 px for primary touch actions.

## <a id="type"></a>Type units

- Type tokens in `rem`, not `px`: text resized to 200 % stays readable without loss (WCAG 1.4.4); fluid sizes — `clamp()` from `rem` plus `vw`, never `vw` alone (zoom must still grow it); never below 12 px for readable text.

## <a id="forced-colors"></a>Forced colors and contrast preference

- High-contrast and forced colors: the interface stays usable with `forced-colors: active` (borders instead of background-only shapes, system colors) and respects `prefers-contrast: more`.

## <a id="browser"></a>In the browser

- Mockups and built screens are looked at in a browser at the project's widths (slot `ui.look`, module `ui-look`; 375/768/1280 by default): overflow, clipped text, its mechanical findings (contrast, accessible names, `target-too-small`).
- Building the screens — the `frontend` direction (slot `patterns`: `web-design-system`, `web-a11y`).
