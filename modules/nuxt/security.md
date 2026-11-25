# Security (Nuxt): signs in code

Nuxt code that violates a client measure and what closes it. Catalog, measures, levels — `../frontend/security.md`; Vue signs — `../vue/security.md`; process — `approaches/process/security.md`.

<a id="signs"></a>
## Signs in code

| Tag | Violates | Closes | Measure |
|---|---|---|---|
| <a id="runtime-config"></a>`secret-in-client-bundle` | a key with permissions, a service token or an upstream password under `runtimeConfig.public` or in a `NUXT_PUBLIC_*` variable; a secret read through `useRuntimeConfig()` in app code | server part of `runtimeConfig` (top level, read only in `server/`), overridden by `NUXT_<KEY>` at run time | [#secrets](../frontend/security.md#secrets) |
| <a id="source-maps"></a>`secret-in-client-bundle` | `sourcemap.client: true` in a production build without a project decision | client source maps off or not served publicly | [#secrets](../frontend/security.md#secrets) |
| <a id="ssr-state"></a>`ssr-shared-state` | a module-level `ref`/`reactive`/`let` in a composable, store or `server/utils` holding request or user data; `routeRules` `swr`/`isr`/`cache` on a page with user data | `useState`, a store per request, `event.context`; HTML cache only for pages equal for every user | [#ssr](../frontend/security.md#ssr) |
| <a id="bff"></a>`bff-open-proxy` | a server route builds the upstream URL from `getQuery`/`getRouterParam`/the body, or forwards all request headers (`proxyRequest` to a URL from data) | a fixed upstream base from server `runtimeConfig`, the path from an allowlist, `encodeURIComponent` on values; only needed headers forwarded | [#csrf](../frontend/security.md#csrf) |
| <a id="bff-auth"></a>`client-only-authorization` | a server route with user data or a state change and no session check (`server/middleware` or the handler) | the session checked in the route or its server middleware; the upstream checks too | [#authz](../frontend/security.md#authz) |
| <a id="cookie"></a>`token-in-web-storage` | a session token set by `useCookie` on the client (not httpOnly) or by `setCookie` without `httpOnly`, `secure`, `sameSite` | `setCookie(event, name, token, { httpOnly: true, secure: true, sameSite: 'lax' })` in a server route | [#session](../frontend/security.md#session) |
| <a id="forward-cookies"></a>`client-credentials-leak` | `useRequestHeaders(['cookie'])` or `event.headers` passed to a `$fetch` whose host is not the API | headers attached only by the API client and the server client, to their base URL | [#csrf](../frontend/security.md#csrf) |
| <a id="csp"></a>`csp-missing` | no CSP in production, or `unsafe-inline`/`unsafe-eval` in `script-src` of the security module config | CSP set by the project's security module (`nuxt-security`) with nonce or hashes (`strict-dynamic`), checked on a production build | [#headers](../frontend/security.md#headers) |

## Audit perimeter

Core `audit` mode (`approaches/process/security-audit.md`), step A. No path given — `app/`, `src/`, `server/`, `shared/`, `nuxt.config.ts`, `app.config.ts`, `Dockerfile`, `.env.example`, without `node_modules/`, `.nuxt/`, `.output/`. Units of distribution between agents — `server/api/` route groups with their utils, then FSD layers of `src/`.
