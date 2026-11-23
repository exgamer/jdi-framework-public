# Visual check of screens

Slot `ui.look`. The check opens screens in a clean headless browser, saves screenshots and prints mechanical findings. The role reads each screenshot with its file reading tool and judges layout, states and copy. A runtime that cannot read images — only the mechanical findings, and «screenshots not viewed» in the result.

## Command

```
python3 {DF}/modules/ui-look/look.py <project root> --task <key> --path /orders --path /orders/new
python3 {DF}/modules/ui-look/look.py <project root> --task <key> --scenario docs/tasks/<key>/look-<name>.json
python3 {DF}/modules/ui-look/look.py <project root> --task <key> --last
```

- The app — slot `ui.app` and `ui_app` of `.jdi/settings.json`. It answers — used as is. It does not — the check starts it, waits and stops it. No URL — pass `--url`.
- Something already answers at the URL — the check uses it, even a server of another copy (`/jdi-parallel` on the same port). A stage copy — its own port in `ui_app` (`url` and `start`).
- The start command stays in the foreground: the check stops its process group. A daemon (`docker compose up -d`) leaves the group — the check warns, stop it yourself.
- Hosts — localhost and the project's stand (`ui_app.stand`) only; `file://` inside the project. A navigation elsewhere (a redirect, a link) is blocked — finding `step-failed`.
- Widths — 375, 768, 1280 (`--widths` — the project's own breakpoints). `--dark` — the dark theme (`prefers-color-scheme: dark`), screenshots `…-dark.png`.
- axe-core — when the project has `node_modules/axe-core` (or env `DF_AXE` names `axe.min.js`): its WCAG A/AA violations are findings too. None — «axe: not installed» in the total line; do not install it for the check.
- A scenario — JSON steps `open`, `click`, `fill`, `press`, `wait`, `shot` (format — the `look.py` docstring). Locators — role and name first, then label, then test id (`test.ui` conventions when the table has them); a name matches a part (`"exact": true` — whole). No fixed sleeps.
- Screenshots — `.jdi/tmp/look/<key>-<time>/`, the newest 10 runs kept. Not committed.
- Runs under the machine slot: one heavy run at a time per project.
- Exit 0 — no findings, 1 — findings, 2 — not run: write the reason as is, never «checked».

## <a id="when"></a>When

Only in a task with a screen (`requirements.md`, «Screens», or UI files in the diff), or in an assessment of a built product (`design.assess`); this check is the `live` mode of `approaches/process/ui-view.md`.

- **Developer** — after the gates are green: run the check on the screens the task changed. Open every screenshot. Fix what is wrong. Run it again until the findings of the task are gone. The last run's line goes into the summary.
- **QA**, mode `tests` — a scenario per state and role of `qa.md` (loading, empty, error, no permission, lots of data — where the test data gives them): one `shot` per state.
- **UI designer** — the mockups `design/*.html`: `--url file://<project root>/docs/tasks/<key>/design/<file>.html` at the same widths; or a local static server on localhost.
- **Reviewer** — `--last`: no run, or «tree changed since» — run the check on the task's screens yourself. Read the screenshots and the findings. A screen of the task not checked and no «not visually verified» line in the result — tag `ui-not-verified`.

## <a id="findings"></a>Findings

| Tag | What the check saw |
|---|---|
| `console-error` | `console.error` or an uncaught error |
| `failed-request` | a response 4xx/5xx or a network failure |
| `duplicate-request` | one fetch/XHR twice or more for one page or step |
| `horizontal-scroll` | the page is wider than the window |
| `broken-image` | a loaded image with natural width 0 |
| `off-screen` | a visible element past the right edge, not inside a scrolling box |
| `clipped-text` | own text cut by `overflow: hidden` without an ellipsis |
| `contrast-below-aa` | own text below 4.5:1 to its background (large text — 3:1); text on an image or gradient — not computed |
| `control-name-missing` | a link, button, field or ARIA control with no accessible name; a placeholder is not a name |
| `img-alt-missing` | a visible image without `alt` (`alt=""` — decorative, fine) |
| `target-too-small` | a target under 24×24 px whose 24 px circle on its centre touches another target or the circle of another small one (WCAG 2.5.8 spacing); an inline link in text — not |
| `html-lang-missing` | `<html>` without `lang` |
| `axe-violation` | an axe-core WCAG A/AA rule failed: `rule-id: n nodes (impact)`; the rules above (contrast, names, alt, `lang`, target size) are off in axe — one defect, one finding |
| `step-failed` | a scenario step did not run; the rest of the scenario at that width skipped |

Known noise: React StrictMode in dev runs effects twice — a `duplicate-request` seen only in dev; say so, or check a production build. Polling and a refetch after an action are not counted. A page with `overflow-x: hidden` on `html`/`body` — no `horizontal-scroll` and no `off-screen`: content past the edge is cut, look at the screenshot. A full-page screenshot: a fixed sidebar or header ends at the window height — not a defect.

A finding the base already has (the same page before the task) — «inherited», not the task's. A request failing because a backend is not running, or an expected answer (401 of an anonymous «who am I») — not a defect: say so, do not fix the client. Contrast is computed only on flat backgrounds; a dark theme — run with `--dark`. What the check cannot see — contrast on images and gradients, alignment, focus order, overlap, wrong copy, a missing state — the role judges on the screenshot.

## <a id="beyond"></a>Beyond look

A site behind the user's sign-in, a defect only their browser shows, a native app or a simulator — the check cannot reach them. The coordinator may offer the runtime's own tools (runtime `ops.md`, row «user's browser and desktop»), only with the user's consent; a role does not ask for them. None — «not visually verified» and what a human checks.
