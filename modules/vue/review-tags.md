# Finding tags (Vue): supplement to the shared catalog

Tags whose mechanism is in Vue 3 or Pinia, in any Vue app. Levels, chain catalog order, security — `approaches/process/review-tags.md`, introduction; web client tags — `../frontend/review-tags.md`. Checked by `tools/lint/lint.py vue` (`lint/RULES.md`, eslint rows — when the project's eslint ran): `vue-sfc-form`, `vue-prop-mutated`, `vue-if-with-for`, `pinia-store-form` and the vue form of `class-too-long`, `design-token-bypassed`; the rest — by the reviewer.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `vue-sfc-form` | [WARNING] | Not `<script setup lang="ts">` (Options API, `defineComponent`, plain JS); props or emits declared by a runtime object; block, macro or import order broken | `conventions.md` items 1–3 |
| `vue-prop-mutated` | [ERROR] | A prop or its field assigned, or bound by `v-model`, in the child | `conventions.md` item 6 |
| `vue-if-with-for` | [WARNING] | `v-if` and `v-for` on one element | `conventions.md` item 7 |
| `vue-naming` | [WARNING] | A component not in PascalCase, a composable without `use` or its file not named by the export, a store not `use<Noun>Store`, an unused signature parameter without `_` | `conventions.md` item 9 |
| `vue-reactivity-misuse` | [WARNING] | A deep `ref` over a large `Set`/`Map` changed in place, `flush: 'sync'` without a reason, a reactive value destructured into a snapshot | `conventions.md` item 10 |
| `pinia-store-form` | [WARNING] | A Pinia store in the options form, or outside its entity `model/` | `conventions.md` item 12 |
| `store-reactivity-lost` | [ERROR] | Store state or getters destructured without `storeToRefs`: the component stops updating | `conventions.md` item 13 |
| `keepalive-misconfigured` | [WARNING] | A component named in `<KeepAlive>` `include`/`exclude` has no `defineOptions({ name })`, or the cache is set in a way that does not keep it | `conventions.md` item 16 |
| `form-schema-scattered` | [WARNING] | A form schema inline in a component, a rule repeated in two schemas, a hand-written submit type next to the schema, a schema without a unit test | `conventions.md` item 17 |
| `vue-template-logic` | [WARNING] | Formatting, filtering or a compound condition in a template expression, a handler of several statements inline | `conventions.md` item 23 |
