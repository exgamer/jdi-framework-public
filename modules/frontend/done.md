# "Done" for UI

Slot `ui.done`. Filled in the result of a task with a screen; what is not verified is stated, not silently "done".

| What | Verified | How |
|---|---|---|
| Browsers | <Chrome, Firefox, Safari — versions supported by the project> | <manually / Playwright> |
| Screen sizes | <mobile ~375, tablet ~768, desktop ~1280+> | <slot `ui.look` run: its line, screenshots viewed; no slot — manually> |
| Locales | <all project locales; long strings, RTL — if any> | |
| Roles | <each role with access to the screen; without permissions — "no permission"> | |
| States | loading, empty, error, no permission, lots of data | <slot `ui.look` scenario per state> |
| Accessibility | keyboard pass of the changed flow, focus in modals, names, contrast | <axe in e2e or the browser extension — if available> |
| Console and network | no new errors or warnings in the console; no failed or duplicate requests | <slot `ui.look` findings — none of the task> |
| Production build | for changes in config, server routes, CSP or third-party scripts — checked on a production build (dev mode relaxes CSP and SSR) | <start — `python3 {DF}/modules/frontend/app.py <project root> --production`> |
| Project checks | linter, types, build, tests | <commands and result> |

The mode of the check — `approaches/process/ui-view.md` (`code` or `live`, named in the result). No browser and no slot `ui.look` (or its run exited 2) — the line "not visually verified" in the result with the reason and a list of what a human should check.
