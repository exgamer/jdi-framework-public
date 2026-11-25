# Design system and layout

Tokens, UI kit, building a screen from a mockup, responsive layout, theming. A tag's finding level — `review-tags.md`.

---

## <a id="tokens"></a>Tokens

Colors, spacing, typography, radii, shadows, z-index, breakpoints, durations — **project design tokens** (CSS variables, Tailwind theme, SCSS tokens), not raw values in components (`design-token-bypassed`).

- Two levels: primitives (`--blue-500`) and semantic tokens (`--color-text-danger`, `--surface-raised`); a component tier (`--button-primary-bg`) — only where the design defines it (`design` `ui.md`, tiers), and it refers to semantic tokens. Components use **semantic** tokens: only they follow a theme switch (dark mode, brand theme).
- A value from a mockup maps to an existing token; a value with no token — a question to the user or designer, not a new arbitrary value.
- A token map (mockup names → project tokens) is kept in project rules and grows with each mockup.

## <a id="silent"></a>Silent failures

An unknown utility class, a misspelled token, an icon name with no file render **nothing** — no build error, no type error. After building from a mockup — check that each used class, token and icon exists (the config, the icon folder), and look at the result in the browser.

## <a id="mockup"></a>Building from a mockup

A task's approved mockups — `docs/tasks/<key>/design/` (`ux.md`, `ui.md` beside them: states, content, tokens, components); the tokens there go into the project's token file first.

1. **Find the target first.** The component almost always exists: search by visible text (i18n key), by name, by look. A new file — only when it is proven absent.
2. **Questions before code:** is the mockup desktop-only (what happens on mobile)? Does it show data the API does not have (no invented field — a question)? Is the text new or does a key exist?
3. **Strip export noise:** fixed frame widths, absolute pixel offsets, `data-*` attributes, redundant flex properties, inline fonts already global; icons drawn as nested boxes → one icon component.
4. **Reuse the UI kit:** buttons, inputs, modals, tables — kit components, not rebuilt from the mockup (`ui-mechanism-duplicated`).
5. **Edit, do not restructure:** prefer a responsive modifier on the existing markup over a new DOM tree.
6. **Verify in the browser** at the project's breakpoints (`done.md`).

## <a id="responsive"></a>Responsive

- Breakpoints — from tokens; mobile/desktop logic — via one project mechanism (a viewport composable/hook, CSS media queries), not `window.innerWidth` or ad-hoc `matchMedia` in components (SSR-unsafe, inconsistent).
- Layout by CSS (grid, flex, container queries) first; different component trees per device — only when the UX really differs (a modal on desktop, a drawer on mobile — one wrapper component).
- Touch targets ≥ 24×24 px, primary touch actions ≥ 44×44 px (as in the `design-web` module, WCAG 2.5.8); hover-only actions have a touch alternative.

## <a id="kit"></a>UI kit

- A kit component has no business logic and no API calls; it is themed by tokens; variants by props, not copies.
- A component used on 2+ screens with the same mechanics moves to the kit (`ui-mechanism-duplicated`); similar markup with different meaning stays separate.
- A component of the task's `ui.md` «Components» that two or more slices draw — a wave 0 kit task in the plan, the slices use it (`approaches/process/planning.md#shared-technique`).
- Icons — one icon component with a name from a fixed set; an icon carrying meaning has an accessible name, a decorative one — `aria-hidden`.

## <a id="styles"></a>Styles

- Component styles are scoped (CSS modules, scoped styles, utility classes); global styles — only resets, tokens, typography base.
- No `!important` and no deep selectors into kit internals; a missing variant — added to the kit.
- Animations respect `prefers-reduced-motion`.

## <a id="theming"></a>Theming

- The saved theme is applied before the bundle by a small blocking script from the same origin in `<head>` (works under a strict CSP, no inline script; no flash of the other theme).
- Text and icons on an accent fill use a semantic per-theme token (`--color-on-accent`) checked in the contrast table, not a library's runtime auto-contrast (`design-token-bypassed`).
