# Nuxt reference example: tariff admin

A small back office for partner parking tariffs, written strictly per the framework rules (core, directions `software` and `frontend`, modules `vue` and `nuxt`). It is a **sample of form**: when unsure how to shape a file or where to put code in a Nuxt project, look here; field names and business rules — from the project. The domain and the admin API are those of the backend reference examples (the `tariff` examples of the Go and Laravel modules): `/admin/v1/tariffs`, `{"data": …, "meta": {page, per_page, total}}`, errors `{"error": {code, message, fields}}`, permissions `parking.admin.tariffs.{view,create,update,delete}`.

- Nuxt 4 (`app/` source folder), Vue 3 `<script setup lang="ts">`, TypeScript strict, zod; no Pinia (shared state — `useState`), no i18n (one-language product: literals allowed), no UI library (own kit on tokens).
- Layout — `../../structure.md#paths`: framework parts in `app/` and `server/`, business code in FSD layers `src/{app,pages,widgets,features,entities,shared}`, root `shared/` — types used by both app and server.
- Scope: login (BFF sets an httpOnly cookie), tariff list with the partner filter and pages in the URL, card, create and edit form, delete; a permission catalog with deny by default; one API client; one error-reporting point; a mock API so screens render without a backend.

## Run

```sh
pnpm install                 # from pnpm-lock.yaml
pnpm dev                     # http://localhost:3000 with the mock API (.env.mock): admin@example.com / admin, viewer@example.com / viewer
cp .env.example .env && pnpm dev:api   # against real services: fill .env first
pnpm lint && pnpm typecheck && pnpm test
pnpm build && pnpm preview   # production build (CSP on)
```

In the framework the example runs in Docker: `modules/nuxt/node-check/run.sh` (README there); screens — `run.sh --serve`, then the `ui-look` check.

## Environment

Every key is a `runtimeConfig` default overridden at **run time** by its variable — one image for all environments; nothing is read from `process.env` at build.

| Variable | Part | When read | What |
|---|---|---|---|
| `NUXT_PUBLIC_API_BASE` | public (browser) | server start | path of the admin API behind the same-origin gateway, e.g. `/admin/v1` |
| `NUXT_IDENTITY_BASE_URL` | server | server start | identity service base URL |
| `NUXT_IDENTITY_SERVICE_TOKEN` | server, secret | server start | service token of the identity service; only from the secret store |
| `NUXT_MOCK_API` | server | server start | `true` — the fixture routes `server/routes/mock-api` answer; default `false` (404) |
| `HOST`, `PORT` | Nitro | server start | set in the image: `0.0.0.0`, `3000` |

An empty required value stops the server at start (`server/plugins/config.ts`); an empty `NUXT_PUBLIC_API_BASE` also fails the client (`createApiClient`). Build-time settings — only `nuxt.config.ts` itself (no env).

## Assumptions

- The gateway in front of the admin API is on the same origin, accepts the session cookie set by `server/api/session/login.post.ts` and checks the `X-CSRF-Token` header against the `tariff_csrf` cookie on writes.
- Identity service (fictional): `POST /v1/sessions` → `{token, expires_in}`, `GET|DELETE /v1/sessions/current` with `Authorization: Bearer`, all with `X-Service-Token`.

## What is where and which rule it shows

| File | Rule |
|---|---|
| `app/pages/**` | thin route wrappers: `definePageMeta({ permission })`, `useSeoMeta`, param parsed and passed, the slice from `@pages/<slice>` (nuxt conventions 1, 19) |
| `app/middleware/01.session.global.ts`, `02.access.global.ts` | global order by name; deny by default: no `permission` in meta and not `public` — 403 via `abortNavigation(createError({ fatal: true }))`; no session — login with a return path (nuxt 14–15) |
| `app/error.vue` | 403 / 404 / other with a way back |
| `app/plugins/01.error-reporting.ts` | `enforce: 'pre'`, `vue:error` and `app:error` to the one reporting point (nuxt 16) |
| `app/plugins/02.api.ts` | the clients created once; a late 401 restores the Nuxt context with `runWithContext` (nuxt 9) |
| `app/types/page-meta.d.ts` | typed route meta: `permission` from the catalog |
| `nuxt.config.ts` | layer aliases; `components.dirs: []` (FSD components imported); `runtimeConfig` with empty defaults; `ssr: false` + `X-Robots-Tag: noindex` for the whole app behind login; `app.keepalive` + `exclude` by name (route files set `defineOptions({ name })`); CSP of `nuxt-security` without `unsafe-*` in `script-src`; `compatibilityDate` |
| `src/app/styles/tokens.css`, `base.css` | primitives and semantic tokens, dark theme, reduced motion; components use only semantic ones |
| `src/shared/ui/*` | kit on tokens: button with busy state, field with label/hint/error ids, input, select, generic table with typed cell slots, pagination, skeleton, empty/error/forbidden state |
| `src/shared/api/apiClient.ts`, `ApiError.ts`, `useApi.ts` | the one `$fetch.create`: base URL, CSRF header on writes, timeout, error normalization, one 401 handler |
| `src/shared/lib/reportError.ts` | the one error-reporting point (`// shortcut:` until the project picks a tracker) |
| `src/shared/lib/queryParam.ts`, `returnPath.ts` | URL values parsed with defaults; a return path only same-origin relative |
| `src/entities/tariff/` | wire ↔ model mapping in `api/`; `useAsyncData` with a getter key holding every parameter (`model/tariffKeys.ts`); filter ↔ URL query; after a change — exactly the lists and the item refreshed (`useTariffRefresh`) |
| `src/entities/session/` | `useState('session')` shared per request; permission catalog `Permission` — unknown names grant nothing; `reset()` clears data on logout and 401 |
| `src/features/tariff-form/` | zod schema in `model/` with tests, create and edit share field rules (`pick`), `createDefaults()`, `watch(id, load, { immediate: true })`, submit lock, server 422 to fields, payload `z.output` |
| `src/features/delete-tariff/`, `login/`, `logout/` | an action: entity API called in the handler, own busy flag, error to the user and the tracker |
| `src/widgets/tariff-table/` | list states: loading skeleton, empty with and without filter, error with retry, no permission; actions by permission |
| `src/pages/tariff-list/` | filter and page in the URL (push), parsed by the entity |
| `server/api/session/{me.get,login.post,logout.post}.ts` | BFF only to hide the service token and keep the session token httpOnly; body by `readValidatedBody` + zod; CSRF check on logout |
| `server/utils/identityClient.ts`, `session.ts` | one server client (base URL and service header from server config, timeout, upstream errors as 502/504); cookie options `httpOnly`, `secure`, `sameSite` |
| `server/routes/mock-api/`, `server/mock/` | fixture backend for screens and `ui-look`; off unless `NUXT_MOCK_API=true` |
| `eslint.config.mjs` | `withNuxt` + stylistic (`commaDangle: never`, `braceStyle: 1tbs`), Vue rules of the `vue` module, `max-lines` for `.vue`, a11y plugin, bans: `process.client/server`, `useAsyncData` without a key, `$fetch`/`fetch`/`useFetch` outside the two clients |
| `vitest.config.ts` | plain Node project for pure logic, `defineVitestProject` (happy-dom) for `*.nuxt.test.ts`, v8 coverage; network mocked by `registerEndpoint` |
| `Dockerfile`, `.dockerignore` | multi-stage, install from the lock, runtime image only `.output`, non-root, `HOST=0.0.0.0` |

## Not done

- E2E (Playwright) — a later batch; component tests cover the form.
- i18n — one-language example; with a second locale every template string becomes a key.
- Error tracker — the reporting point logs to the console until a tracker is chosen (slot `org.service`).
