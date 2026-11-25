# Finding tags (Nuxt): supplement to the shared catalog

Tags whose mechanism is in Nuxt 4, in any Nuxt app. Levels, chain catalog order, security — `approaches/process/review-tags.md`, introduction; Vue tags — `../vue/review-tags.md`; web client tags — `../frontend/review-tags.md`. Checked by `tools/lint/lint.py vue` with profile `nuxt` (`lint/RULES.md`): `nuxt-client-check-legacy`, `async-data-key-incomplete` (a missing key), `runtime-config-baked` (`process.env`) and the Nuxt form of `hydration-mismatch`, `ssr-shared-state`, `api-client-bypassed`, `secret-in-client-bundle`, `seo-missing`; the rest — by the reviewer.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `nuxt-page-not-thin` | [WARNING] | A route file in `app/pages/` holds markup, requests or logic beyond meta, SEO and the page slice | `conventions.md` item 1 |
| `nuxt-component-unresolved` | [ERROR] | A component tag that resolves to nothing or to another component: name clash without `pathPrefix`, an FSD component used without import | `conventions.md` item 3 |
| `nuxt-auto-import-duplicated` | [INFO] | An auto-imported API imported by hand | `conventions.md` item 4 |
| `nuxt-client-check-legacy` | [WARNING] | `process.client`/`process.server` instead of `import.meta.client`/`import.meta.server` | `conventions.md` item 5 |
| `nuxt-context-after-await` | [ERROR] | `useNuxtApp`, `useRuntimeConfig` or another context composable called after an `await` in setup, middleware or a plugin | `conventions.md` item 9 |
| `async-data-key-incomplete` | [ERROR] | A `useAsyncData`/`useFetch` key without a request parameter, or one key for two pages | `conventions.md` item 10 |
| `async-data-for-action` | [WARNING] | `useAsyncData`/`useFetch` called in a click or submit handler instead of the entity API | `conventions.md` item 11 |
| `runtime-config-baked` | [ERROR] | `process.env` read in `nuxt.config.ts`, a dev address as a default: the value is fixed at build and `NUXT_*` does not override it | `conventions.md` item 13 |
| `nuxt-error-flow` | [WARNING] | Denial or a fatal error not through `createError` (`fatal: true`) and `error.vue`; global middleware order not set by the name | `conventions.md` items 14–15 |
| `nuxt-plugin-mode` | [ERROR] | Browser code in a plugin without the `.client` suffix; a plugin others depend on without `enforce`/`dependsOn` | `conventions.md` item 16 |
| `nuxt-config-form` | [INFO] | `compatibilityDate` changed in passing, `optimizeDeps.include` without a reason, `pageTransition` on a fragment-root page | `conventions.md` items 2, 18 |
| `nuxt-deploy-image` | [WARNING] | The runtime image holds sources or `node_modules` beyond `.output`, runs as root, single stage, or the server listens only on localhost | `structure.md#deploy` |
| `bff-open-proxy` | [SECURITY] | A server route forwards a path, host or URL from the request to an upstream (open proxy, SSRF), or passes the user's cookies and headers to a host that is not the API | `security.md#bff` |
