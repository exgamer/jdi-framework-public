# Client state

Where browser-only state lives. Server data — `data.md` (query cache), not here. A tag's finding level — `review-tags.md`.

---

## <a id="ladder"></a>The narrowest place

The rule (narrowest scope, derived values computed, server data not copied) — slot `patterns` (`code-client`), `#state`. Web ladder — choose the first that fits (`state-too-wide`):

1. **Local component state** — one component (open, hover, draft value).
2. **URL** — must survive reload or be shareable (filters, tab, selected item) — `patterns/routing.md`.
3. **Subtree context** (provide/inject, React context) — a tightly coupled subtree (a form and its fields, a board and its columns).
4. **Page-level shared state** (SSR-safe per-request state of the framework) — one page, several widgets.
5. **Global store** — only when **two or more unrelated routes or widgets** read or change it (current user, permissions, theme, feature flags).

Derived values — `computed`, selectors, `useMemo`.

## <a id="store-rules"></a>Global store

- A store is a noun and lives in `entities` (`useSessionStore`, `usePreferencesStore`); "one store for everything" — no.
- Setup/functional form with explicit actions; components do not mutate store fields directly from markup.
- Reading keeps reactivity (`storeToRefs`, selectors), not a destructured snapshot.
- State is serializable: no `Date` objects, class instances, functions, DOM nodes — SSR transfers state as JSON.
- <a id="reset"></a>**Session reset** — slot `patterns` (`code-client`), `#session-reset` (`state-not-reset-on-logout`). Web form: stores (`$reset` or an equivalent), the query cache, `localStorage`/`IndexedDB` of the user, open realtime channels.

## <a id="scope"></a>Selected scope

A global choice of scope (tenant, organization, site) that filters every list — global store state.

- Every list query key has the scope in it; a scope change refetches the lists (`data.md#query-keys`).
- The user changes the scope — list filters and the page reset. The first set at app start — a silent refetch that keeps the filters from the URL.
- A persisted scope keeps its owner's user id; another account drops it (`state-not-reset-on-logout`).
- After permissions load, the scope is checked against the available ones: not available — the first available one, none — the no-permission state.

## <a id="ssr-state"></a>SSR

On the server one module instance serves **all requests**. Mutable state at module level (`const state = reactive({})`, a module-level `let`, a singleton store created outside the request) is shared between users — one user's data leaks to another (`ssr-shared-state`; the general rule — slot `architecture` (`modularity`), `#no-global-state`). Only per-request state: the framework's request-scoped state, a store created per request, or client-only code.

## <a id="persisted"></a>Persisted state

- `localStorage` / `IndexedDB` — only non-sensitive preferences and drafts (theme, column widths, unsent comment); never tokens or personal data (`token-in-web-storage`).
- A persisted shape has a version; a changed shape — migration or reset, not a crash on old data.
- Read on the client only (`hydration-mismatch`).

## <a id="leaks"></a>Leaks

Timers, listeners, observers, router hooks, subscriptions, sockets — released on unmount or scope dispose (`subscription-leak`). A long-lived cache does not grow without bound: limits or eviction.
