# Security (Vue): signs in code

Vue code that violates a client measure and what closes it. Catalog, measures, levels — `../frontend/security.md`; process — `approaches/process/security.md`.

<a id="signs"></a>
## Signs in code

| Tag | Violates | Closes | Measure |
|---|---|---|---|
| <a id="v-html"></a>`unsafe-html-render` | `v-html` with data (API, CMS, markdown, user input) not passed through a sanitizer; `innerHTML` through a template ref | the project's sanitizing directive (DOMPurify with an allowlist) or a `computed` returning sanitized HTML; plain text — `{{ }}` | [#xss](../frontend/security.md#xss) |
| <a id="url-binding"></a>`unsafe-html-render` | `:href`/`:src`/`:action` bound to a URL from data without a protocol check (`javascript:`, `data:`) | a helper that parses the URL and allows only `http(s):` (and `mailto:` where needed) | [#xss](../frontend/security.md#xss) |
| <a id="attrs-spread"></a>`unsafe-html-render` | `v-bind="obj"` of an object from data onto an element: an `on*` or `href` key becomes an attribute | bind known props one by one | [#xss](../frontend/security.md#xss) |
| <a id="runtime-template"></a>`client-code-injection` | a template string from data compiled at run time (the full build with `template:` from data, `compile()`), a component for `:is` picked by a name from data | templates only in `.vue` files; `:is` — from a fixed map of allowed components | [#xss](../frontend/security.md#xss) |
| <a id="store-persist"></a>`token-in-web-storage` | a Pinia persist plugin storing a token or a whole user store in `localStorage` | token — httpOnly cookie; persist only listed non-sensitive keys | [#session](../frontend/security.md#session) |

## Audit perimeter

Core `audit` mode (`approaches/process/security-audit.md`), step A. No path given — `src/` and the build config (`vite.config.*`, `.env*` examples), without `node_modules/` and `dist/`. Units of distribution between agents — FSD layers, then slices. A meta-framework module (slot `security`, «Audit perimeter») replaces it.
