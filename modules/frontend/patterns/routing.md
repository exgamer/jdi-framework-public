# Routing and access

Routes, params, guards, redirects, deep links. Client security — `security.md`. A tag's finding level — `review-tags.md`.

---

## <a id="params"></a>Params

- Route params and query values are strings (or arrays): parsed and validated before use — `Number(id)` with a NaN check, an enum check, a default (`route-param-unparsed`). Comparing a raw param with a number is always false.
- A wrong or missing param — a 404 view or a redirect to a valid default, not a broken screen.
- Human-readable and stable URLs (`/projects/ABC/issues/ABC-123`); an entity key in the URL, not an internal index.

## <a id="deep-links"></a>Deep links

- Every screen state a user may share is addressable: a selected issue in a side panel — in the URL (`?issue=ABC-123` or a nested route), so the link opens the same view.
- A modal opened over a list keeps the list in the background when navigated to from the list, and opens as a full page from a direct link.
- Back closes the panel or modal rather than leaving the page.

## <a id="guards"></a>Guards

- Auth guard: no session → login with a return path; the return path is a relative path checked as such (starts with `/`, not `//`) or from an allowlist (`client-open-redirect`).
- Role guard: before render, to avoid flashing forbidden content; the server decides access anyway (`client-only-authorization`).
- Saved scope (tenant, object) — checked against the loaded permissions before use: [`state.md#scope`](../architecture/state.md#scope).
- Permissions in the UI come from one place (a permissions model from the session or the API), not `role === 'admin'` checks scattered across components. Menu, guard and buttons read one catalog (`<resource>.<action>`) and one map «route → permission».
- A route without a rule is closed: denied, unless it is in an explicit list of public routes (`route-guard-fail-open`). Why: a new page added without a rule must not open to every role.
- The guard waits for the permissions to load before its first check. A denial shows the 403 screen, not a silent redirect; a redirect — only from the entry point (`/`), with `replace` (`route-guard-fail-open`).
- Hidden actions: a button the user cannot use is hidden or disabled with a reason, consistently across screens.

```
// bad: a route without a rule is open
const rule = routeRules[path]; if (!rule) return allow()
// good: closed unless public
if (publicRoutes.has(path)) return allow()
const rule = routeRules[path]; if (!rule || !can(rule)) return deny(403)
```

## <a id="token-url"></a>Tokens in the URL

A token in the query (magic link, invite, password reset) is used once and removed from the URL immediately with `replace` — otherwise it stays in history, logs and the `Referer` header (`token-in-url`).

## <a id="locale"></a>Locale in routes

Links — via the locale-aware route helper, not hardcoded locale prefixes (`/ru/...`) (`i18n-missing-locale`). A page switched to client-only rendering — `seo.md`.

## <a id="split"></a>Code splitting

Each route is a lazy chunk; heavy parts of a page (editor, charts) — lazy inside it, with a placeholder (`web-performance-budget`).
