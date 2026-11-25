# Coding rules (Vue)

Vue 3 + TypeScript rules for writing and review, any Vue app with or without a meta-framework. Rules of any web client — direction `frontend` (`../frontend/checklist.md`); here — their Vue form and Vue's own traps. A violation is a review finding with the item's tag; module chain order — `core/contract.md`, «How a role takes a slot».

---

## Component file

1. <a id="script-setup"></a>**`<script setup lang="ts">` only** (tag `vue-sfc-form`): no Options API, no `defineComponent`, no plain-JS blocks. One form keeps typing and review the same in every file.
2. <a id="sfc-order"></a>**Fixed order** (tag `vue-sfc-form`): blocks `<script setup>` → `<template>` → `<style>`; macros `defineOptions` → `defineProps` → `defineEmits` → `defineModel`, after the imports. Import groups: vue and libraries → aliases (`@shared/…`) → relative → `import type`.
3. <a id="typed-api"></a>**Props and emits — by a generic type** (tag `vue-sfc-form`), not a runtime object; event names — kebab-case in the template, the camelCase key in `defineEmits`.
   ```ts
   // bad
   const props = defineProps({ id: Number })
   // good
   const props = defineProps<{ id: number; title?: string }>()
   const emit = defineEmits<{ saved: [id: number]; cancelled: [] }>()
   ```
4. <a id="multi-root"></a>Several root nodes in a template are allowed. A component that receives attributes and has several roots binds `$attrs` to one of them (`inheritAttrs: false` via `defineOptions`).
5. <a id="file-size"></a>A `.vue` file over ~300 lines mixing markup and logic — split: logic to a composable or the slice `model/`, parts to child components (tag `class-too-long`). Not split — a 1–2 line justification as the first comment of `<script>`, as core `class-too-long` (`../../core/style.md`, «Code form»).

## Data flow

6. <a id="props-down"></a>**Props down, events up; a prop is never changed** (tag `vue-prop-mutated`): no assignment to a prop or its field, no `v-model` on a prop. Two-way binding — `defineModel`; a local copy — a `ref` initialized from the prop and a `watch` when the prop must reset it.
7. <a id="if-for"></a>**No `v-if` and `v-for` on one element** (tag `vue-if-with-for`): filter in a `computed` or put `v-if` on a wrapping `<template>`. `v-if` runs first and has no access to the loop item.
8. <a id="list-key"></a>`v-for` always has `:key` with a stable id — frontend [#list-key](../frontend/checklist.md#list-key).

## Names

9. <a id="names"></a>**Names** (tag `vue-naming`): a component — PascalCase file and tag (`TariffCard.vue`, `<TariffCard>`); a composable — `use<Name>`, the file named by its export (`useTariffs.ts`); a store — `use<Noun>Store`; an unused parameter kept for a signature — starts with `_` (other unused code — deleted, tag `dead-code-left`).

## Reactivity

10. <a id="reactivity"></a>**Reactivity form** (tag `vue-reactivity-misuse`): a large `Set`/`Map` or a big object replaced as a whole — `shallowRef` and `triggerRef` after an in-place change (a deep proxy costs on every access); `watch(..., { flush: 'sync' })` — only when a write must reach readers before the next tick, with a comment why; a value from props or a store kept reactive — `toRef`/`computed`, not a destructured copy.
11. <a id="reuse"></a>**Check VueUse before a helper** (tag `stdlib-reimplemented`): debounce, event listeners, storage, media queries, intersection — the project's VueUse function when installed; a new dependency — frontend [#web-vitals](../frontend/checklist.md#web-vitals).

## State (Pinia)

12. <a id="pinia-setup"></a>**Setup stores only** (tag `pinia-store-form`): `defineStore('id', () => { … return { … } })`, not the options object; the store lives in the slice `model/` of its entity — form of `../frontend/architecture/state.md#store-rules`.
13. <a id="store-to-refs"></a>**State and getters are read through `storeToRefs`** (tag `store-reactivity-lost`); actions — from the store directly. A plain destructure is a snapshot that stops updating.
    ```ts
    // bad
    const { user } = useSessionStore()
    // good
    const session = useSessionStore()
    const { user } = storeToRefs(session)
    ```
14. <a id="store-reset"></a>Every user store has a reset action called on logout and user switch — frontend [#session-reset](../frontend/checklist.md#session-reset).

## Lifecycle and cache

15. <a id="keepalive-cleanup"></a>**A component under `<KeepAlive>` stops its timers, listeners and subscriptions in `onDeactivated` too** and restarts them in `onActivated` (tag `subscription-leak`): `onBeforeUnmount` is not called while the component is cached; polling — `../frontend/patterns/realtime.md#polling`.
16. <a id="keepalive-name"></a>**A component listed in `<KeepAlive>` `include`/`exclude` sets `defineOptions({ name })`** (tag `keepalive-misconfigured`): the match is by component name; without it the list silently does nothing.

## Forms

Form of `../frontend/patterns/forms.md` with zod (VeeValidate or the project's form library around it):
17. <a id="form-schema"></a>**The schema — in a model file of the slice, with a unit test** (tag `form-schema-scattered`): one rule — in one schema, reused by create and edit; the submit payload type — `z.output<typeof schema>`, not a hand-written copy.
18. <a id="form-defaults"></a>Initial values — one default object (`createDefaults()`), used on open and on reset; not repeated literals (tag `stale-form-state`).
19. <a id="form-reload"></a>An edit form loads by `watch(() => props.id, load, { immediate: true })` — a new `id` reloads and resets values and errors (tag `stale-form-state`) — frontend [#form-reset](../frontend/checklist.md#form-reset).

## Templates and styles

20. <a id="no-raw-text"></a>An app with i18n has no raw text in templates: `t('key')` / `$t('key')` (tag `i18n-missing-locale`) — frontend [#web-i18n](../frontend/checklist.md#web-i18n).
21. <a id="tokens"></a>**Styles — `<style scoped>` on design tokens** (tag `design-token-bypassed`): `var(--color-…)`, `var(--space-…)` or the project's utility classes; no hex, `rgb()`, raw `px` sizes in components; `v-bind()` in CSS — only for runtime values, not to pass raw colors — form of `../frontend/patterns/design-system.md#tokens`. Kit components (`shared/ui`) take variants by props, themed by tokens.
22. <a id="mockup"></a>A screen with an approved mockup is built from it (`docs/tasks/<key>/design/`) — `../frontend/patterns/design-system.md#mockup`; the mockup's tokens go into the project's token file before the components (tag `mockup-deviation`).
23. <a id="template-simple"></a>**The template only binds** (tag `vue-template-logic`): a field, a call, one condition (a comparison or a named flag) choosing between two values, a string with one value (class, id, link); formatting, filtering, a compound condition — a `computed` or a function in the slice `lib/` with a unit test; an event handler longer than one call — a named function in `<script>`; `flag || undefined` (the attribute only when set, `aria-*`) — binding. A rule in markup is not tested and is repeated in the next template that needs it. A subject-area rule (who may act, what a state means) — not here but in the feature model (frontend [#dumb-components](../frontend/checklist.md#dumb-components), `business-logic-in-component`); this item — display logic.

   ```vue
   <!-- bad -->
   <dd>{{ tariff.graceMinutes ? `${tariff.graceMinutes} min` : 'None' }}</dd>
   <button @click="busy = true; save(form); emit('saved')">Save</button>

   <!-- good -->
   <dd>{{ formatGrace(tariff.graceMinutes) }}</dd>
   <button @click="submit">Save</button>
   ```
