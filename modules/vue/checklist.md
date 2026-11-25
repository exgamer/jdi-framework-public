# Vue checklist

Hard Vue 3 + TypeScript rules, one line each, for any Vue app with or without a meta-framework. How to read and marks **E**/**W**/**I** — `core/checklist.md`, introduction. Rules of any web client — `../frontend/checklist.md`.

## Component

1. **W** <a id="script-setup"></a>`<script setup lang="ts">` only: no Options API, no `defineComponent`; fixed block, macro and import order; props and emits typed by a generic (`vue-sfc-form`). — `conventions.md` items 1–3
2. **E** <a id="props-down"></a>A prop is never assigned or bound by `v-model`; two-way — `defineModel` (`vue-prop-mutated`). — frontend [#dumb-components](../frontend/checklist.md#dumb-components); `conventions.md` item 6
3. **W** <a id="if-for"></a>No `v-if` with `v-for` on one element (`vue-if-with-for`). — `conventions.md` item 7
4. **W** <a id="names"></a>Component PascalCase, composable `use*` with the file named by its export, store `use<Noun>Store` (`vue-naming`). — `conventions.md` item 9
5. **W** <a id="file-size"></a>A `.vue` file over ~300 lines mixing markup and logic — split (`class-too-long`). — core [#readable](../../core/checklist.md#readable); `conventions.md` item 5

## State and reactivity

6. **W** <a id="pinia-setup"></a>Pinia — setup stores only, in the entity `model/` (`pinia-store-form`). — frontend [#narrow-state](../frontend/checklist.md#narrow-state); `conventions.md` item 12
7. **E** <a id="store-to-refs"></a>Store state and getters read through `storeToRefs`, not a plain destructure (`store-reactivity-lost`). — `conventions.md` item 13
8. **W** <a id="reactivity"></a>Large `Set`/`Map` — `shallowRef` + `triggerRef`; `flush: 'sync'` only with a reason (`vue-reactivity-misuse`). — `conventions.md` item 10
9. **E** <a id="keepalive-cleanup"></a>Under `<KeepAlive>` timers and subscriptions are stopped in `onDeactivated` too (`subscription-leak`). — frontend [#cleanup](../frontend/checklist.md#cleanup); `conventions.md` item 15
10. **W** <a id="keepalive-name"></a>A component named in `<KeepAlive>` `include`/`exclude` sets `defineOptions({ name })` (`keepalive-misconfigured`). — `conventions.md` item 16
11. **W** <a id="reuse"></a>A helper VueUse already has — not written again (`stdlib-reimplemented`). — `conventions.md` item 11

## Forms, templates, styles

12. **W** <a id="form-schema"></a>zod schema in the slice model file with a unit test; submit type `z.output<typeof schema>` (`form-schema-scattered`). — frontend [#field-errors](../frontend/checklist.md#field-errors); `conventions.md` item 17
13. **E** <a id="form-reload"></a>Edit form: one default object, `watch(id, load, { immediate: true })` (`stale-form-state`). — frontend [#form-reset](../frontend/checklist.md#form-reset); `conventions.md` items 18–19
14. **E** <a id="no-raw-text"></a>App with i18n — no raw text in templates (`i18n-missing-locale`). — frontend [#web-i18n](../frontend/checklist.md#web-i18n); `conventions.md` item 20
15. **W** <a id="tokens"></a>`<style scoped>` on design tokens; no hex, `rgb()` or raw `px` in components (`design-token-bypassed`). — frontend [#design-tokens](../frontend/checklist.md#design-tokens); `conventions.md` item 21
16. **E** <a id="v-html"></a>`v-html` — only through the project's sanitizing directive or a sanitized `computed` (`unsafe-html-render`). — frontend [#client-security](../frontend/checklist.md#client-security); `security.md`
17. **W** <a id="template-simple"></a>The template only binds: formatting, filters, compound conditions — `computed` or a `lib/` function with a unit test; a handler longer than one call — a named function (`vue-template-logic`). — `conventions.md` item 23
