# design

UI/UX design module (`kind: "design"`, `core/modules.md`): for a task with new or changed screens `/jdi` runs a design step after the analyst — the UX designer, then the UI designer — and the user approves the mockups before code. Works next to any direction with a user interface (frontend, mobile). What holds for any surface is here; one surface's practices — in a module on this one: `design-web`, `design-mobile` (own slot `design.surface`).

## What it does

- **UX designer** (`jdi-ux`) → `docs/tasks/<key>/ux.md`: users and jobs, flows with branches, screens with all states, information architecture, forms, content and microcopy, accessibility (WCAG 2.2 AA), a cognitive walkthrough and a heuristic pass.
- **UI designer** (`jdi-ui`) → `ui.md` and `design/`: the project's visual system extended (or 2–3 directions for a new look), tokens in the W3C DTCG format, components with states, the contrast table, breakpoints, motion, mockups as static HTML pages on the tokens, hand-off for the developer.
- **Assessment of a built product** (`/jdi-ux assess code|live`, slot `design.assess`, `assess.md`) → `ux-review.md`: in any project, alone or in the `design` dimension of `/jdi-audit` — what matters for the project first, roles and key jobs (confirmed by the user), scenarios step by step, Nielsen's heuristics, WCAG 2.2 AA, visual hierarchy and consistency; aesthetics and comparison — a separate «Opinion»; research with people — a plan, not done. Mode `code` — by the code, `live` — the running app or a stand on the user's «yes» (`approaches/process/ui-view.md`).
- `verify.py` — program check (slot `design.verify`): mockups for every screen, required states, DTCG tokens and references, contrast recounted from the tokens, no raw colors or px/rem sizes in mockups, alt texts, labels, accessible names.
- `tokens.py` — import from a design tool (slot `design.import`, `ui.md#import`): a W3C design tokens export (Figma Variables, Tokens Studio) → CSS variables by a map «design-tool name → project token»; names the map lacks — a list for the user, never made-up tokens.
- With the `ui-look` module the UI designer looks at the mockups at 375/768/1280 (`look.py`, slot `ui.look`).
- Before approval: an independent review of the design results (`design.checklist`, `design.tags`). After approval: the architect plans from the design, the developer builds from the mockups, the reviewer compares the screen with them.

## Contents

- `ux.md`, `ui.md` — practices (own slots `design.ux`, `design.visual`); `results.md` — result forms (`design.results`).
- `checklist.md`, `review-tags.md` — for the review of the design results in the design step (own slots `design.checklist`, `design.tags`; not merged into code review).
- `skills/jdi-ux/`, `skills/jdi-ui/`, `agents/jdi-ux.md`, `agents/jdi-ui.md` — the roles (slot `roles`; order — slot `design.roles`).
- `examples/` — a whole training task on fictional data: `examples/docs/tasks/UI-1/requirements.md`, `examples/docs/tasks/UI-1/ux.md`, `examples/docs/tasks/UI-1/ui.md`, `examples/docs/tasks/UI-1/design/tokens.json`, `examples/docs/tasks/UI-1/design/tokens.css`, `examples/docs/tasks/UI-1/design/tariffs.html`; an assessment of a built product — `examples/docs/tasks/UX-1/ux-review.md`; a token import — `examples/import/export.tokens.json`, `examples/import/token-map.json`, `examples/import/frame-names.txt` and its result `examples/import/tokens.css`.

## How to connect

1. In `.jdi/modules.json` next to the UI direction: `{"name": "design-web", "source": "{DF}/modules/design-web"}` or `design-mobile` — `design` comes by `requires`; `design` alone — no surface practices (or the «Extras» step of `install.sh --ui`: preselected: `design-web` — by `recommends` of the `frontend` direction or the `vue` stack, also on a repeat run with `design` and no surface module, not for a Node backend without `frontend`; `design-mobile` — by a mobile project file).
2. `install.sh <project>` — installs the two roles.
3. A task with screens: `/jdi tariff list for the admin panel with search and creation` — the design step runs by itself when the analyst's «Screens» has a new or changed screen.
