# UI design practices

What the UI designer (`jdi-ui`) works by and the reviewer checks: a visual system first, screens from it. A finding's level — `review-tags.md`.

---

## <a id="existing"></a>The project's system first

- The project already has a look (tokens, a UI kit, screens): the designer reads it first and extends it; a new look — only when the task asks for one (a new product, a redesign), named in `ui.md`.
- A new product or a redesign — two or three visual directions (mood: type, color, density, shape) in `ui.md`, one recommended with the reason; the chosen one becomes the system.
- Reuse over invention: a kit component that fits is used as is; a new variant — added to the kit's component, not drawn as a copy.

## <a id="tokens"></a>Design tokens

- Three tiers: **primitives** (`color.blue.500`, `space.4`) → **semantic** (`color.text.danger`, `color.surface.raised`) → **component** (`button.primary.bg`) only where a component needs its own knob. Screens and components use semantic tokens: only they follow a theme.
- Format — W3C Design Tokens Community Group spec 2025.10 (DTCG): `design/tokens.json`, each token `{"$value", "$type"}` (`$type` may sit on the group), references `{color.blue.500}`, a group's own token — `$root`; values as strings (`"#1a1b1e"`, `"16px"`) or the spec's objects (color `{colorSpace, components, alpha, hex}`, dimension `{value, unit}`) — exports of Style Dictionary and Tokens Studio fit as they are. Types `color`, `dimension`, `fontFamily`, `fontWeight`, `duration`, `cubicBezier`, `number`, `shadow`, `typography`, `border`, `transition`, `gradient`, `strokeStyle`. The same names go to code (CSS variables `--color-text-danger`, `design/tokens.css`) — one source, the program checks they agree.
- Themes — the base file plus `design/tokens.<theme>.json` with only the tokens that differ (`tokens.dark.json`); every contrast pair is listed per theme (column «Theme»).
- Colors — scales built in OKLCH (even perceived steps, predictable contrast), stored as hex or `oklch()`; brand colors keep their exact values.
- A value without a token in a mockup is a defect, not a shortcut.

## <a id="color"></a>Color and contrast

- Contrast (WCAG 2.2 AA): body text ≥ 4.5:1, large text (≥ 24 px, or ≥ 18.66 px bold) ≥ 3:1, UI component boundaries, icons and focus indicators ≥ 3:1 against adjacent colors. Every text/background pair used is in the contrast table of `ui.md` — the program recounts it (`verify.py`).
- Status colors (success, warning, danger, info) — each with an icon or text, never by color alone; each has its own text-on-surface pair.
- Dark theme is designed, not inverted: surfaces get lighter with elevation, saturated colors are toned down; its pairs are in the contrast table with «Theme» `dark`, recounted against `tokens.dark.json`.
- High-contrast and forced colors: the interface stays usable with `forced-colors: active` (borders instead of background-only shapes, system colors) and respects `prefers-contrast: more`.

## <a id="type"></a>Typography

- One family for the interface (two at most: text and display); system fonts are a valid choice for speed.
- A modular scale (ratio 1.2–1.25) with 5–7 sizes; body 16 px (1 rem) on the web, line height 1.4–1.6 for text, 1.1–1.3 for headings; line length 45–75 characters.
- Type tokens in `rem`, not `px`: text resized to 200 % stays readable without loss (WCAG 1.4.4); fluid sizes — `clamp()` from `rem` plus `vw`, never `vw` alone (zoom must still grow it); never below 12 px for readable text.
- Layouts survive the user's text spacing (line height 1.5, paragraph spacing 2×, letter 0.12, word 0.16 — WCAG 1.4.12): no fixed heights on text containers.
- Numbers in tables — tabular figures; truncation with a full value available (tooltip, wrap).

## <a id="space"></a>Space, layout, shape

- A 4/8 px spacing grid; spacing expresses grouping (related items closer than unrelated — proximity).
- Layout: mobile first; breakpoints from tokens; a column grid for pages, container queries for components that live in different widths; content reflows at 320 CSS px wide without horizontal scrolling, except data tables and maps (WCAG 1.4.10).
- Radii, borders and shadows — a few tokens used consistently; elevation means a layer (menus, dialogs), not decoration.
- Density by context: data-heavy tools — compact with comfortable targets; consumer screens — airy.

## <a id="components"></a>Components and states

- Every interactive component is designed in all states: default, hover, focus-visible, active/pressed, disabled (with the reason available), loading, error, selected — and its sizes and variants as props, not copies.
- Focus indicator: visible and never removed; ≥ 3:1 against the adjacent colors (WCAG 1.4.11, the AA floor); the target — a ≥ 2 px outline around the control with ≥ 3:1 between its focused and unfocused pixels (2.4.13, AAA, the recommended level).
- Icons — one set, one stroke and grid; an icon with meaning has a text label or an accessible name; a decorative one is hidden from screen readers.
- Inventory in `ui.md`: component, from the kit or new, variants, states, accessible name rule.

## <a id="platforms"></a>Platforms (mobile apps)

- iOS — Human Interface Guidelines, Android — Material 3: native navigation (tab bar and back on iOS, the system back and top app bar on Android), native controls where users expect them; one brand across both, not one platform's look forced on the other.
- Font scaling: iOS Dynamic Type and Android font scale up to the largest accessibility sizes — layouts wrap and scroll, nothing truncates silently; sizes in `pt`/`sp` from the type tokens.
- Safe areas and insets: content clear of the notch, the home indicator and system bars; edge-to-edge backgrounds.
- Targets: 44×44 pt on iOS, 48×48 dp on Android; spacing between targets ≥ 8.
- Dark mode, reduced motion, bold text and increased contrast settings of the system — followed.

## <a id="motion"></a>Motion

- Motion explains a change (where an item went, what opened); 100–200 ms for small changes, 200–400 ms for large, standard easing tokens; nothing blocks input.
- Reduced motion: transitions become fades or instant; no parallax and no autoplay without a pause.

## <a id="mockups"></a>Mockups

- Mockups are static HTML pages in `docs/tasks/<key>/design/`, one per screen (`<screen>.html`), opened in a browser: real copy from `ux.md`, realistic data (long names, empty and huge lists, the locale's formats), every state of the screen as its own section with a heading.
- Styles only through the task's tokens (`design/tokens.css` generated from `tokens.json`, or the project's token file): no raw colors or px/rem sizes in mockups — `verify.py` checks it; images with `alt`, controls with labels — the mockup is accessible too.
- Each screen at the project's breakpoints (at least a phone and a desktop width), light and dark when the product has both.
- The mockup is the contract for the developer: what is not in it (a state, a breakpoint) is a question, not an invention (the UI direction's «building from a mockup» rule, slot `patterns`).

## <a id="handoff"></a>Hand-off

`ui.md` ends with what the developer needs: new and changed tokens, new components and kit changes, assets (icons, images with sizes and formats), the contrast table, breakpoints, motion tokens, and what is deliberately left to the developer.
