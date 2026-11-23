# Viewing an interface: two modes

Any role that judges screens — the developer's «done», the reviewer of a UI diff, QA, the UX assessment of a built product (slot `design.assess`), the system audit's `design` dimension — works in one of two modes and names it in the result (`Mode: code` / `Mode: live`). Why: a verdict on screens nobody saw reads as «checked»; the mode says what the verdict rests on.

## <a id="code"></a>Mode `code` — the interface by its code

No run. Read the routes, pages, components, texts and styles: which screens and roles exist, the states each screen handles (loading, empty, error, no permission), the primary action, forms and validation messages, texts, the markup accessibility (labels, alt, roles, focus handling), the use of the design system (tokens, kit components). Evidence — `file:line`.

What code cannot show — layout and visual hierarchy, real contrast, clipping, behaviour at widths and in the dark theme, timing, the console and network: the line «not visually verified: <reason>» and what a human or a `live` run should check.

## <a id="live"></a>Mode `live` — the running interface

The app runs: started locally by slot `ui.app` (the code of the task's own project — as `ui.look` does; an assessment or an audit of a product — only on the user's «yes» to run its code), or a stand (`ui_app.stand` of `.jdi/settings.json`) — only on the user's «yes», and with test accounts the user gives per role (never real users' accounts or data — `core/principles.md#live-data`). A password stays out of the brief, the result and the report: a `ui.look` scenario with a login — only in `.jdi/tmp/` (not committed), or the user logs in themselves. The check — slot `ui.look`: pages or step scenarios per role at the project's widths, the dark theme where the product has one, edge data (empty, long, many) where the test data gives it; every screenshot is read; the mechanical findings (console, network, layout, accessibility) are judged, not copied. Evidence — the screenshot file or the finding line.

`live` includes the `code` pass: a defect seen on a screen is traced to its `file:line` when the code is at hand.

## <a id="choose"></a>Which mode

- `live` — when slot `ui.look` is filled and the app starts or a stand is given, with the «yes» where `#live` needs it; otherwise `code`, with the reason (no slot, no «yes», no stand or accounts, the start failed — the exit 2 reason of `ui.look` as is).
- A runtime that cannot read images — `live` gives only the mechanical findings: «screenshots not viewed».
- What neither mode reaches (a site behind the user's sign-in, a native app on a device) — the runtime's own tools with the user's consent (runtime `ops.md`, «user's browser and desktop»), else «not visually verified».
