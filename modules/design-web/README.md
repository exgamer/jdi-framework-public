# design-web

Web surface of the UI/UX design module (`kind: "design"`, on `design` by `requires`): what holds for a web interface only — layout, target sizes, type units, forced colors, checks in the browser (`web.md`, slot `design.surface`). The roles, the result forms, `verify.py`, the checklist and tags — in `design`.

## How to connect

In `.jdi/modules.json` next to the `frontend` direction: `{"name": "design-web", "source": "{DF}/modules/design-web"}` — `design` comes with it; the installer preselects it in «Extras» by `recommends` of the `frontend` direction or the `vue` stack (a first setup; a repeat run — when `design` is listed without a surface module); a Node backend without `frontend` does not get it. With `ui-look` the designers look at the mockups in a browser.
