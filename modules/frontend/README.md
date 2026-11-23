# frontend

Direction module "web client" (`kind: "direction"`, `core/modules.md`, «Direction module»): common practice for any web client, independent of the stack. Stands on `software` (`requires`); stacks (Vue/Nuxt, React/Next…) stand on this module and add their form (slots `structure`, `conventions`, example). Chain — `/jdi` (slot `chain` not filled).

- Attaching: the line `{"name": "frontend", "source": "{DF}/modules/frontend"}` in the project's `.jdi/modules.json`.
- `checklist.md` — one-line rules (slot `checklist`), `review-tags.md` — tags (slot `review.tags`), `security.md` — client threats, tags and measures (slot `security`), `done.md` — "done" for UI (slot `ui.done`, declared in `software`).
- `architecture/` (slot `architecture`): `layers.md` — layers and slices (Feature-Sliced Design), component kinds; `data.md` — one API client, server vs client state, query keys, races, BFF; `state.md` — where client state lives, store rules, reset on logout, SSR state.
- `patterns/` (slot `patterns`, read by task topic): `forms`, `lists` (tables, filters in the URL, pagination, bulk actions, boards), `errors` (UI states, error handling), `routing` (params, deep links, guards), `design-system` (tokens, building from a mockup, responsive), `optimistic` (optimistic updates, drag-and-drop reorder), `realtime` (WebSocket/SSE, merging into the cache), `performance`, `a11y`, `seo`, `testing`, `migration` (legacy layout → layers).
- `lint/greps.json` — line rules (slot `lint`): secrets in the bundle, token in web storage, raw HTML, `eval`, `postMessage` to `'*'`, a predictable random token, a CDN script without integrity, an index as a list key.
- `app.py` — how to start the client for a visual check (slot `ui.app`): the start script of `package.json` and the dev server port.
- UI autotests — slot `test.ui`; visual check of screens — slot `ui.look` (modules of kind `test`).
