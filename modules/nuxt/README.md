# Module nuxt: the Nuxt framework

Nuxt 4 rules for any Nuxt app: layout (thin `app/pages`, FSD layers in `src/`, framework folders outside the layers), server render, data loading, runtime config, middleware and plugins, page cache, SEO, server routes (BFF), tokens and UI kit, tests, deploy image. Stands on `vue` (`requires`; `../vue/README.md`) → `frontend`. A role reads `layers` slots down the chain `software` → `frontend` → `vue` → `nuxt`; the layout slots (`structure.paths`, `structure.tests`) — from this module (`replace`).

| File | Contents |
|---|---|
| `checklist.md` | Nuxt **checklist**: hard rules one line each with anchors — developer and review use it with the core, frontend and Vue checklists |
| `conventions.md` | rules with reasons and examples: structure and config, server render, data, runtime config, routing, SEO, server routes, tokens, checks |
| `structure.md` | path layout (FSD + Nuxt), an existing domain-folder layout, tests, analyzer and project files, deploy image |
| `review-tags.md` | finding tags whose mechanism is in Nuxt, with level; report names — `tag-names.json` |
| `security.md` | Nuxt signs of client vulnerabilities (public runtime config, SSR state, BFF, cookies, CSP) and the audit perimeter |
| `lint/profile.py`, `lint/RULES.md` | Nuxt rules of the Vue analyzer (`tools/lint/lint.py vue`, profile `nuxt`) and what they catch |
| `examples/tariff/` | reference example: a small back office on FSD layers (map «file → rule» — its `README.md`) |
| `node-check/` | the example's Docker stand: install, eslint, typecheck, tests, build ([README](node-check/README.md)) |

The app for the screenshot check starts by the frontend slot `ui.app` (`dev` script, port 3000). Screens are built from the task's approved mockups (`docs/tasks/<key>/design/`); with `design-web` and `ui-look` in the project list the design step and the screenshot check run by themselves.
