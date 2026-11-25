# Nuxt checklist

Hard Nuxt 4 rules, one line each. How to read and marks **E**/**W**/**I** — `core/checklist.md`, introduction. Vue rules — `../vue/checklist.md`; web client rules — `../frontend/checklist.md`.

## Structure

1. **W** <a id="thin-page"></a>`app/pages/*` — `definePageMeta`, `useSeoMeta` and the page slice import only (`nuxt-page-not-thin`). — frontend [#feature-modules](../frontend/checklist.md#feature-modules); `conventions.md` item 1; `structure.md#paths`
2. **E** <a id="components"></a>Auto-registered components — `pathPrefix` or unique names; FSD components imported from the slice `index` (`nuxt-component-unresolved`). — `conventions.md` item 3
3. **I** <a id="auto-imports"></a>Auto-imported APIs not imported by hand; types — `import type` (`nuxt-auto-import-duplicated`). — `conventions.md` item 4

## Server render

4. **E** <a id="client-only"></a>Browser APIs only in `onMounted` or under `import.meta.client`; client markup — `<ClientOnly>`; `localStorage` in a client branch with `try/catch` (`hydration-mismatch`). — frontend [#ssr](../frontend/checklist.md#ssr); `conventions.md` items 5, 6, 8
5. **W** <a id="legacy-check"></a>No `process.client`/`process.server` (`nuxt-client-check-legacy`). — `conventions.md` item 5
6. **E** <a id="use-state"></a>Shared state on the server — `useState('key')`, never a module-level `ref` (`ssr-shared-state`). — frontend [#ssr](../frontend/checklist.md#ssr); `conventions.md` item 7
7. **E** <a id="context-await"></a>`useNuxtApp`, `useRuntimeConfig` and other context composables — before the first `await` (`nuxt-context-after-await`). — `conventions.md` item 9

## Data and config

8. **E** <a id="async-key"></a>`useAsyncData`/`useFetch` key holds every request parameter (`async-data-key-incomplete`). — frontend [#server-state](../frontend/checklist.md#server-state); `conventions.md` item 10
9. **W** <a id="action-call"></a>A user action — the entity API called in the handler, not `useAsyncData` (`async-data-for-action`). — `conventions.md` item 11
10. **E** <a id="api-client"></a>No `$fetch`/`useFetch` past the API client in `src/shared/api` (`api-client-bypassed`). — frontend [#api-client](../frontend/checklist.md#api-client); `conventions.md` item 12
11. **E** <a id="runtime-config"></a>No `process.env` in `nuxt.config.ts`, no dev-address defaults; values overridden by `NUXT_PUBLIC_*` at run time (`runtime-config-baked`). — `conventions.md` item 13
12. **E** <a id="public-secret"></a>No secret in `runtimeConfig.public` (`secret-in-client-bundle`). — frontend [#client-security](../frontend/checklist.md#client-security); `security.md#runtime-config`

## Routing and plugins

13. **W** <a id="deny"></a>Global middleware order by name; denial — `abortNavigation(createError({ statusCode: 403, fatal: true }))`, `error.vue` for 403/404/other (`nuxt-error-flow`). — `conventions.md` items 14–15
14. **E** <a id="plugins"></a>Browser-only plugin — `*.client.ts`; a depended-on plugin — `enforce: 'pre'` (`nuxt-plugin-mode`). — `conventions.md` item 16
15. **W** <a id="page-cache"></a>Page cache — global `app.keepalive` + `exclude` by name, not `definePageMeta({ keepalive })` (`keepalive-misconfigured`). — `conventions.md` item 17
16. **W** <a id="seo"></a>`useSeoMeta` on every page; `ssr: false` route — `noindex` and out of the sitemap in the same change (`seo-missing`). — frontend [#seo](../frontend/checklist.md#seo); `conventions.md` item 19

## Server, design, delivery

17. **E** <a id="bff-name"></a>Server route — `server/api/<path>/<name>.<method>.ts` (`file-wrong-location`). — `conventions.md` item 20
18. **E** <a id="bff-client"></a>Outside calls from `server/` — one server client in `server/utils/` (`api-client-bypassed`). — `conventions.md` item 21
19. **W** <a id="tokens"></a>Tokens — `src/app/styles/tokens.css`, UI library theme on semantic tokens, kit in `src/shared/ui` (`design-token-bypassed`). — frontend [#design-tokens](../frontend/checklist.md#design-tokens); `conventions.md` item 22
20. **W** <a id="deploy"></a>Runtime image — only `.output`, non-root, `HOST=0.0.0.0`, multi-stage (`nuxt-deploy-image`). — `structure.md#deploy`
21. **I** <a id="config-form"></a>`compatibilityDate` not changed in passing; `optimizeDeps.include` with a reason; fragment-root page — `viewTransition` (`nuxt-config-form`). — `conventions.md` items 2, 18
