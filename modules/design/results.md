# Design result forms

Files of the UI design step and of the assessment of a built product in `docs/tasks/<key>/` (slot `design.results`). `verify.py` reads the marked tables and the mockups, and checks every listed section is present (English or Russian heading) and «Walkthrough», «Components», «Hand-off» are not empty; other sections are free text. Example — `examples/docs/tasks/UI-1/`.

## `ux.md` — UX designer

Sections: «Users and jobs» (jobs to be done from `requirements.md`), «Flows» (numbered steps per scenario with branches; a `mermaid` flowchart allowed), «Screens», «Content» (button labels, headings, error and empty texts), «Accessibility», «Walkthrough» (cognitive walkthrough and heuristic pass, `ux.md#walkthrough` of the module rules), «Open questions».

«Screens» — a table, one row per screen the task adds or changes:

| Screen | File | Purpose | Primary action | States |
|---|---|---|---|---|
| Tariff list | tariffs.html | find and open a tariff | Create tariff | loading, empty, error, no permission, success |

- **File** — the mockup `design/<file>` the UI designer draws; one file per screen.
- **States** — comma-separated; `loading`, `empty`, `error` are required — present, or `<state> n/a: <reason>`.

## `ui.md` — UI designer

Sections: «Direction» (the project's look extended, or 2–3 directions with a recommendation for a new look), «Tokens» (new and changed, the file), «Components» (kit or new, variants, states, accessible name), «Contrast», «Breakpoints», «Motion», «Hand-off».

«Contrast» — a table, one row per text/background or component/background pair the mockups use (`verify.py` finds a mockup rule's `color` + `background` pair without a row; inherited pairs — by eye):

| Foreground | Background | Ratio | Need | Use |
|---|---|---|---|---|
| color.text.primary | color.surface.base | 15.3 | 4.5 | body text |

- **Foreground**, **Background** — token names of `design/tokens.json` (or the project token file named in «Tokens») or literal colors (`#1a1a1a`, `rgb(…)`, `oklch(…)`).
- **Ratio** — WCAG contrast ratio, one decimal; **Need** — `4.5` (text), `3` (large text, UI components, focus), `7` (AAA); `4.5:1` is fine.
- **Theme** (optional column) — a theme of `tokens.<theme>.json`; empty — the base tokens. A translucent foreground is blended over the background; the background must be opaque.

## `ux-review.md` — assessment of a built product

`/jdi-ux assess code|live` (`assess.md`) → `docs/tasks/<key>/ux-review.md` (in a system audit — `<id>/design.md` of the run, the same form). Sections, in order:

- «UX» — the summary in plain words: the mode (`Mode: code` or `Mode: live`, `approaches/process/ui-view.md`), the roles and their key jobs, the main problems (up to 5) with what they cost the users; a report quotes it as is.
- «Context» — the project's priorities (`assess.md#priorities`), the screens in scope, the assumptions.
- «Scenarios» — a table, one row per key job: role, job, steps, screens, result (`ok`, `slow`, `dead end`, `error without recovery`, `not run: <reason>`), screenshots.
- Findings — the sections and tables of `approaches/process/review.md`, «Persistence», plus the columns `Screen` (the screenshot file or the route; `code` — the route) and `Fix`; the file and line — where the code is known.
- «Opinion» — aesthetics, brand, comparison with similar products (`assess.md#opinion`); no tags.
- «Research plan» — whom to ask, what, which test, what decision it informs (`assess.md#research`).
- «Not checked» — what the mode did not reach («not visually verified: <reason>», roles without an account, screens out of scope).

`verify.py <project root> <key>` (a file elsewhere, as in a system audit — `verify.py --review <path>`) checks the form: the sections present (English or Russian heading), a `Mode:` line in «UX», every finding row with a catalog tag of the design or `ui.look` catalogs and a screen or a file, «Scenarios» not empty.

## `design/`

- `tokens.json` — DTCG 2025.10 tokens (`ui.md#tokens` of the module rules): every token `{"$value", "$type"}` (or the group's type), string or object values, references `{group.name}` resolve; `tokens.<theme>.json` — a theme's differing tokens.
- `tokens.css` — the same tokens as CSS variables (`--color-text-primary`, aliases via `var()`), the only place with raw values; a color must equal its token in `tokens.json`. A copy of the project's token file — that file named in «Tokens»; a name it lacks is written in `ui.md` (new or mockup-only; short forms `a.b.h1/h2`, `a.b.x`, `y` count): `verify.py` checks it.
- `<screen>.html` — one per «Screens» row; styles via `var(--…)`; images with `alt`; inputs, selects and textareas with a label (`<label for>`, wrapping `<label>`, `aria-label` or `aria-labelledby`); buttons and links with text or an accessible name.
