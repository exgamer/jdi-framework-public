# Direction frontend security

Client measures and tags on top of the core process (`approaches/process/security.md`: threat model, modes, level rules, secrets, cryptography and logs). The client is not trusted: everything shipped to the browser is public and can be changed by the user; the server decides access. The client's job — not to leak the session, not to run foreign code, not to leak one user's data to another, not to send the user where an attacker wants. A module does not weaken core measures.

<a id="catalog"></a>
## Security tag catalog

Level — only in column «Level» (O-24); level rules — the core catalog header (`approaches/process/security.md`, «Security tag catalog»). Core tags apply as well: `hardcoded-secret`, `weak-crypto` (`Math.random()` for a token, nonce, ID), `sensitive-data-in-logs` (console, error tracker, analytics).

| Tag | Level | Essence | Signs |
|---|---|---|---|
| `secret-in-client-bundle` | [SECURITY] | a secret (API key with permissions, service token, an LLM provider key, a BaaS service-role or admin key) in client code, public build variables or public runtime config; an LLM SDK allowed to run in the browser | `lint/greps.json` |
| `token-in-web-storage` | [SECURITY] | session token in `localStorage`, `sessionStorage`, IndexedDB or a script-accessible cookie instead of an httpOnly cookie | `lint/greps.json` |
| `unsafe-html-render` | [SECURITY] | HTML from data inserted without sanitization (`innerHTML`, `v-html`, `dangerouslySetInnerHTML`, `{@html}`), a `javascript:` / `data:` URL from data in a link or `src`, user-uploaded SVG rendered inline | `lint/greps.json` (candidate) |
| `client-code-injection` | [SECURITY] | data reaches `eval`, `new Function`, `setTimeout`/`setInterval` with a string, a dynamic `import()` or script `src` built from data | `lint/greps.json` (candidate) |
| `client-csrf-missing` | [SECURITY] | a state-changing request on a cookie session without a CSRF token or `SameSite` | — |
| `client-credentials-leak` | [SECURITY] | a request with credentials (`credentials: 'include'`, `withCredentials`) or the CSRF token goes to a host that is not the API: a URL from data, a base URL not checked at build | — |
| `client-open-redirect` | [SECURITY] | navigation to a URL from a query parameter, `postMessage` or API data without an allowlist or a relative-path check | — |
| `client-only-authorization` | [SECURITY] | access closed only by hiding in the UI or a route guard, the server does not check | — |
| `token-in-url` | [SECURITY] | a token in the URL (query, fragment) not removed after use; an auth token in a WebSocket or download URL that is long-lived | — |
| `client-oauth-flow-weak` | [SECURITY] | the browser runs OAuth/OIDC unsafely: implicit flow (`response_type=token`), code without PKCE, `state` not checked on the callback, `code` and `state` left in the URL, tokens in JS storage (`token-in-web-storage`); a client secret in the bundle — `secret-in-client-bundle` | `lint/greps.json` |
| `ssr-shared-state` | [SECURITY] | mutable module-level state on the server render shared between requests — one user's data reaches another | — |
| `postmessage-origin-unchecked` | [SECURITY] | a `message` listener acts without checking `event.origin` (and the message shape); `postMessage` with sensitive data to target `'*'` | `lint/greps.json` (candidate) |
| `prototype-pollution` | [SECURITY] | untrusted JSON, query or form data deep-merged or assigned by dynamic keys without blocking `__proto__`, `constructor`, `prototype` | — |
| `user-content-external-resources` | [WARNING] | user-authored content (markdown, rich text, comments) loads images or other resources from any external host: the reader's IP, time and the fact of reading reach the author (tracking pixel) | — |
| `sensitive-data-persisted` | [WARNING] | personal data or authenticated API responses kept in `localStorage`, IndexedDB or a service worker cache without need and without clearing on logout | — |
| `csp-missing` | [WARNING] | no Content-Security-Policy, or it has `unsafe-inline`/`unsafe-eval` or wildcards without a reason | — |
| `clickjacking-unprotected` | [WARNING] | pages with actions can be framed by any site: no `frame-ancestors` (or `X-Frame-Options`) | — |
| `third-party-script-unchecked` | [WARNING] | an external script or style from a CDN without Subresource Integrity, or a new third-party script not approved by the user | `lint/greps.json` (candidate) |

<a id="measures"></a>
## Measures by topic

<a id="secrets"></a>
- **Secrets** (`secret-in-client-bundle`): the client holds only public things (API base URL, a public analytics or maps key restricted by domain). Anything granting permissions — on the server or a BFF route (`architecture/data.md#bff`); server secrets — in server-only config, never in public runtime config or `VITE_` / `NEXT_PUBLIC_` / `NUXT_PUBLIC_` variables. An LLM provider key — never in the client, and the SDK's browser mode (`dangerouslyAllowBrowser`) is not used: calls go through own server, which applies the core measures for LLM features (`approaches/process/security.md#llm`). BaaS (Supabase, Firebase): the anon or public key is public by design — the database and storage rules are the only protection (backend direction, slot `security`, `#baas`); the service-role or admin key never reaches the client. A new env variable — in the example env file in the same change. Production source maps — not publicly served unless the project decided so (they ship comments and internal paths).

<a id="session"></a>
- **Session** (`token-in-web-storage`, `token-in-url`): the token — an httpOnly, `Secure`, `SameSite=Lax/Strict` cookie set by the server; never in JS storage. Cookies the client sets — via the framework's cookie helper with `secure` and `sameSite`, no auth data in them. Logout calls the server to end the session (not only deletes the cookie) and clears client state (`architecture/state.md#reset`). A token in a magic link or invite — used once and removed from the URL with `replace`; a WebSocket, SSE (`EventSource` cannot set headers) or file download — the session cookie or a short-lived single-use ticket, not the session token in the URL; a reconnect authenticates again. OAuth/OIDC (`client-oauth-flow-weak`): authorization code with PKCE (`S256`), `state` generated per attempt and checked on the callback, no implicit flow; preferably a BFF does the code exchange and keeps tokens behind an httpOnly cookie; the callback removes `code` and `state` from the URL with `replace`.

<a id="xss"></a>
- **Output and code** (`unsafe-html-render`, `client-code-injection`): the framework's escaping by default; HTML from data (CMS, rich text, markdown) — through a sanitizer with an allowlist (DOMPurify or the framework's sanitize directive) on render; links and `src` from data — only `http(s):` (and `mailto:` where needed), checked by URL parsing, not a prefix regex; user-uploaded SVG — as `<img>`, never inline. External images and media in user-authored content (`user-content-external-resources`) — not loaded from the author's host: proxied or re-uploaded through own server, or rendered as a link; CSP `img-src` without a wildcard backs it; loading them as is — the user's decision. Rich text: parse pasted HTML in an inert document (`DOMParser`, not a live element: nothing loads or runs). Cut resource tags (`img`, `iframe`, `object`, `embed`, `link`, `style`, `script`, `svg`, media) before the editor schema reads it. The editor's link and image commands take only allowed protocols. A sanitizer schema that allows `id` or `name` — prefixes them (DOMPurify `SANITIZE_NAMED_PROPS`, rehype-sanitize `clobberPrefix`): against DOM clobbering. An image in user content — only by an address from the server's attachment list of that record. No `eval`, `new Function`, string timers; Trusted Types where the project enforces them.

<a id="csrf"></a>
- **CSRF** (`client-csrf-missing`): with a cookie session — a CSRF token on every state-changing request (added once in the API client, `architecture/data.md#api-client`) and `SameSite` cookies; GET never changes state.
- **Credentials only to the API** (`client-credentials-leak`): credentials and the CSRF token are attached only in the API client and only to its base URL; a request to any other host (a URL from data, a third-party service) — without them. The base URL comes from build config, checked at build: `https://` (plain `http://` — only local development) and the exact host; a path from data is joined to it, an absolute URL from data is not passed to the API client.

<a id="navigation"></a>
- **Navigation** (`client-open-redirect`): a return URL — a relative path (starts with `/`, not `//` or `/\`) or a host from an allowlist; external links from data — `rel="noopener noreferrer"`.

<a id="authz"></a>
- **Permissions** (`client-only-authorization`): a hidden button or a route guard is a convenience; every API call is checked by the server. Admin-only screens in the public bundle are not a secret — endpoints they call must be protected anyway.

<a id="ssr"></a>
- **Server render** (`ssr-shared-state`): only per-request state on the server (`architecture/state.md#ssr-state`); data fetched with the user's credentials is not put into a shared server cache; HTML caching (CDN, ISR) — only for pages identical for every user, never for authenticated content.

<a id="messaging"></a>
- **Cross-window messages** (`postmessage-origin-unchecked`): a `message` listener checks `event.origin` against an allowlist and validates the payload shape; `postMessage` names the exact target origin; iframes of third parties — `sandbox` with the minimum permissions.

<a id="input"></a>
- **Untrusted data in objects** (`prototype-pollution`): parsed JSON, query and form data are mapped into typed objects by known keys (a schema), not deep-merged; dynamic keys — a `Map` or `Object.create(null)`. A value inserted into a URL path — `encodeURIComponent` (no path injection into API calls).

<a id="storage"></a>
- **Data in the browser** (`sensitive-data-persisted`): only what is needed offline is persisted; personal data — not in `localStorage`; a service worker does not cache authenticated API responses unless designed, and clears them on logout.

<a id="headers"></a>
- **Security headers** (`csp-missing`, `clickjacking-unprotected`): set by the server or BFF, checked in a **production build** (dev mode relaxes them). CSP — scripts from own origin or by nonce/hash (`strict-dynamic` where supported), no `unsafe-inline`/`unsafe-eval` in `script-src`; a new external service — its exact hosts in `script-src`/`connect-src`/`img-src`/`frame-src`, a wildcard — only with a reason; `frame-ancestors 'self'` (or `none`); `Referrer-Policy: strict-origin-when-cross-origin`; `Permissions-Policy` off for unused features; HSTS on HTTPS hosts; a CSP report endpoint when the project has one.

<a id="third-party"></a>
- **Third-party code** (`third-party-script-unchecked`, `dependency-risk`): a new third-party script (analytics, chat, A/B) — only on the user's decision, loaded from a pinned version with `integrity` + `crossorigin` or self-hosted, and it gets no access to tokens; packages (need, checks before adding, lockfile, audit in CI) — slot `patterns` (`code-dependencies`).

<a id="forms"></a>
- **Forms and files**: client validation is UX only — the server validates; file type and size checked on the server; downloaded files from data — via `Content-Disposition: attachment` from the server, not a blob of untrusted HTML opened in the app origin; personal data fields — `autocomplete` set correctly, passwords never prefilled from storage.
