# Module vue: Vue 3 + TypeScript

Rules of any Vue 3 app with or without a meta-framework: single-file components, props and events, reactivity, Pinia, KeepAlive, forms with zod, templates and styles on design tokens. Stands on `frontend` (`requires`; `../frontend/README.md`); a meta-framework stands on it (`nuxt`). A role reads `layers` slots (checklist, conventions, tags, security, structure) down the chain `software` → `frontend` → `vue` → meta-framework; on conflict the more specific module wins.

| File | Contents |
|---|---|
| `checklist.md` | Vue **checklist**: hard rules one line each with anchors — developer and review use it with the core and frontend checklists |
| `conventions.md` | rules with reasons and examples: component file, data flow, names, reactivity, Pinia, KeepAlive, forms, templates and styles |
| `structure.md` | Vue + Vite app files, where tokens and the UI kit live, tests; layers and paths — `frontend` |
| `review-tags.md` | finding tags whose mechanism is in Vue or Pinia, with level; report names — `tag-names.json` |
| `security.md` | Vue signs of client vulnerabilities (`v-html`, URL bindings, attribute spread, run-time templates) and the audit perimeter |
| `lint/engine.py`, `lint/RULES.md` | Vue analyzer (`tools/lint/lint.py vue`): host checks, frontend line rules, eslint-plugin-vue rules through the project's eslint; what it catches. Reference example — none of its own: the rules are shown on the Nuxt module's example |

Screens are built from the task's approved mockups (`docs/tasks/<key>/design/`, `../frontend/patterns/design-system.md#mockup`); with the `design-web` and `ui-look` modules in the project list the design step and the screenshot check run by themselves. The agent checks the rules without a row in `lint/RULES.md`, and the eslint rows when the run says «eslint: not run».
