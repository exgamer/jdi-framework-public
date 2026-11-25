# Coding rules (Nuxt)

Nuxt 4 rules for writing and review. Vue rules — `../vue/conventions.md`; rules of any web client — `../frontend/checklist.md`; layout — `structure.md`. A violation is a review finding with the item's tag; module chain order — `core/contract.md`, «How a role takes a slot».

---

## Structure and config

1. <a id="thin-page"></a>**A file in `app/pages/` is a thin wrapper** (tag `nuxt-page-not-thin`): `definePageMeta`, `useSeoMeta`, route params read and passed on, the page slice imported from `@pages/<slice>`. No markup beyond the slice component, no requests, no business logic — `../frontend/architecture/layers.md`, «Framework parts outside the layers».
   ```vue
   <script setup lang="ts">
   import { TariffListPage } from '@pages/tariff-list'
   definePageMeta({ middleware: 'auth' })
   useSeoMeta({ title: () => t('tariffs.title') })
   </script>
   <template><TariffListPage /></template>
   ```
2. <a id="compat-date"></a>`compatibilityDate` in `nuxt.config.ts` is changed only by its own task (it switches framework behavior) (tag `nuxt-config-form`).
3. <a id="components"></a>**Auto-registered components** (`app/components/`) — with `pathPrefix` or unique names (tag `nuxt-component-unresolved`): an unknown or shadowed tag renders an empty element with no build error. FSD components are imported from the slice `index`, not auto-registered.
4. <a id="auto-imports"></a>**Auto-imported APIs are not imported by hand** (`ref`, `computed`, `useRoute`, `useFetch`, `navigateTo`…) (tag `nuxt-auto-import-duplicated`); types — an explicit `import type`.

## Server render

5. <a id="client-only"></a>**Browser APIs** (`window`, `document`, `localStorage`, `matchMedia`) — only in `onMounted` or under `if (import.meta.client)` (tag `hydration-mismatch`); never at the top level of `<script setup>` or a composable. `process.client`/`process.server` — replaced by `import.meta.client`/`import.meta.server` (tag `nuxt-client-check-legacy`).
6. <a id="client-branch"></a>Markup that differs on the client — `<ClientOnly>` with a fallback, not `v-if="isClient"` (tag `hydration-mismatch`).
7. <a id="use-state"></a>**State shared across components on the server — `useState('key', init)`**, never a module-level `ref`/`reactive` in a composable (tag `ssr-shared-state`): the module lives across requests — one user's data reaches another.
   ```ts
   // bad: one instance for all requests
   const filters = ref<Filters>({})
   export const useFilters = () => filters
   // good
   export const useFilters = () => useState<Filters>('tariff-filters', () => ({}))
   ```
8. <a id="storage"></a>`localStorage` — only in a client branch, read in `try/catch` (blocked storage throws) (tag `hydration-mismatch`) — `../frontend/architecture/state.md#persisted`.
9. <a id="context-await"></a>**Context composables before the first `await`** (tag `nuxt-context-after-await`): `useNuxtApp`, `useRuntimeConfig`, `useRoute`, `useState`, `useI18n` in setup, middleware and plugins; after an `await` the instance is lost («nuxt instance unavailable»). Need it later — take it into a variable first.

## Data

10. <a id="async-key"></a>**`useAsyncData`/`useFetch` — an explicit key with every parameter** of the request (tag `async-data-key-incomplete`): a getter key built from all of them — `useAsyncData(() => ['tariffs', page.value, status.value].join(':'), () => tariffApi.list(...))`; a key shared by two pages keeps stale data — `../frontend/architecture/data.md#query-keys`.
11. <a id="action-call"></a>**A user action** (click, submit, delete) — a direct call of the entity API in the handler, then `refresh()` of the affected data; not `useAsyncData`/`useFetch` in the handler (tag `async-data-for-action`) — `../frontend/architecture/data.md#loading-by-trigger`.
12. <a id="api-client"></a>**Every request — through the project's API client** in `src/shared/api` (one `$fetch.create` instance with base URL, CSRF header and the 401 handler); entities call it from `api/`; a bare `$fetch`/`useFetch('/api/…')` elsewhere — tag `api-client-bypassed`.

## Runtime config

13. <a id="runtime-config"></a>**Values from the environment — `runtimeConfig`, overridden at run time** by `NUXT_*` / `NUXT_PUBLIC_*` variables (tag `runtime-config-baked`): no `process.env` in `nuxt.config.ts` (the value is baked into the build), no `process.env.X || 'https://dev…'` defaults; a default — empty, checked at start. Secrets — only in the server part of `runtimeConfig` (`security.md#runtime-config`).

## Routing

14. <a id="middleware"></a>**Middleware**: `*.global.ts` run in alphabetical order — the order is set by the name (`01.auth.global.ts`); a named one — via `definePageMeta({ middleware })` (tag `nuxt-error-flow`).
15. <a id="deny"></a>**Denial and fatal errors** (tag `nuxt-error-flow`): access denied — `return abortNavigation(createError({ statusCode: 403, fatal: true }))`; a missing record — `createError({ statusCode: 404, fatal: true })`; `app/error.vue` renders 403, 404 and other — `../frontend/patterns/errors.md#where`; which routes are denied — `../frontend/patterns/routing.md#guards`.
16. <a id="plugins"></a>**Plugins** (tag `nuxt-plugin-mode`): browser-only code — `*.client.ts`, server-only — `*.server.ts`, no suffix — runs on both; a plugin others depend on — `enforce: 'pre'` or `dependsOn`.
17. <a id="page-cache"></a>**Page cache** — global `app.keepalive` in `nuxt.config.ts` with `exclude` by component name (`../vue/conventions.md#keepalive-name`), not `definePageMeta({ keepalive })`: per-page cache is dropped on leaving (tag `keepalive-misconfigured`); what a list keeps — `../frontend/patterns/lists.md#return`.
18. <a id="transitions"></a>A page whose root is a fragment — `viewTransition`, not `pageTransition` (`<Transition>` needs one element); `vite.optimizeDeps.include` for a CommonJS dependency — with a comment why (tag `nuxt-config-form`).

## SEO

19. <a id="seo"></a>**`useSeoMeta` on every page** (tag `seo-missing`); not needed when the whole app is `ssr: false` and closed from indexing (`noindex` — robots meta in `app.head` or `X-Robots-Tag` on the `/**` route rule; `noindex` on another route closes only it); a `routeRules` route with `ssr: false` gets `X-Robots-Tag: noindex` (`headers` in the same rule) and leaves the sitemap in the same change; an app behind login — `ssr: false` for the whole app and `noindex` — `../frontend/patterns/seo.md`.

## Server routes (BFF)

20. <a id="bff-name"></a>**A server route — `server/api/<path>/<name>.<method>.ts`** (`tariffs/index.get.ts`, `tariffs/[id].put.ts`) (tag `file-wrong-location`); only for the reasons in `../frontend/architecture/data.md#bff`.
21. <a id="bff-client"></a>**Outside calls from `server/` — one server client** in `server/utils/` (base URL and service headers from server `runtimeConfig`, timeout, error normalization) (tag `api-client-bypassed`); the body and query — `readValidatedBody`/`getValidatedQuery` with a zod schema (tag `type-safety-off`).

## Design tokens and UI kit

22. <a id="tokens"></a>**Tokens — CSS variables in `src/app/styles/tokens.css`**, included once by `css` in `nuxt.config.ts`; a UI library theme (`app.config.ts`, the library's theme config) maps to semantic tokens, not raw colors; the kit — `src/shared/ui` (tag `design-token-bypassed`) — `../frontend/patterns/design-system.md#tokens`, `../vue/conventions.md#tokens`.

## Checks

23. <a id="build"></a>A change in `server/`, `nuxt.config.ts`, `app.config.ts` or `app/plugins/` — `npx nuxi build` before «done»: server code and config errors show only in the build — core [#verify-run](../../core/checklist.md#verify-run).
24. <a id="tests"></a>Tests — `structure.md#tests`; deploy image — `structure.md#deploy` (tag `nuxt-deploy-image`); analyzer and project files — `structure.md#checks`.
