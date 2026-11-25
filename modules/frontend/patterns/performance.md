# Performance

Core Web Vitals and runtime cost of a web client. A tag's finding level — `review-tags.md`.

---

## <a id="budget"></a>Budgets

- **LCP** ≤ 2.5 s, **INP** ≤ 200 ms, **CLS** ≤ 0.1 (75th percentile, field data when the project has it); a change does not make them worse (`web-performance-budget`).
- Bundle: the size of the entry chunk and of a route chunk is watched (a bundle analyzer of the build); a jump — explained in the result.
- A measurement beats a guess: Lighthouse / the browser performance panel / the framework's devtools before and after a performance change.
- A page audit in CI (Lighthouse CI and similar, against the running app): first record a baseline of the current pages, then set thresholds from it. Why: a threshold guessed before the baseline fails every run or catches nothing.

## <a id="loading"></a>Loading

- Routes and heavy parts (rich editor, charts, maps, date libraries with locales) — lazy chunks with a placeholder of the same size.
- <a id="deps"></a>**A new dependency** — need and checks (maintenance, license, vulnerabilities) — slot `patterns` (`code-dependencies`), `#need`, `#check`; on the web — its size by bundlephobia or the build analyzer; a small function is not a reason for a large library; tree-shakeable imports (`import { x } from 'lib'`, not the whole namespace).
- Images: explicit width and height (or aspect ratio), modern format (AVIF/WebP), responsive `srcset`, lazy below the fold, eager + high priority for the LCP image.
- Fonts: subset, `font-display: swap`, preload only the fonts above the fold.
- Third-party scripts (analytics, chat) — deferred, loaded after interaction or idle; each one approved (`security.md`).

## <a id="render"></a>Rendering

- Long lists — pagination or virtualization (`lists.md`).
- No heavy computation in render: derived data — memoized/computed by its inputs; expensive work — in a worker or on the server.
- Input handlers that trigger work — debounced or throttled; scroll and resize listeners — passive and throttled.
- Re-renders: a component re-renders only when its inputs change; large objects are not recreated on every render as props (stack form — slot `conventions`).
- Layout thrashing: no reading layout (`offsetHeight`) right after writing styles in a loop.

## <a id="network"></a>Network

- Requests in parallel when independent; no waterfalls of dependent requests the server could join (a BFF or an API change — `architecture/data.md#bff`).
- Cache headers for static assets (hashed file names, long `max-age`); API responses — the query cache with a sensible stale time instead of refetching on every mount.
- Prefetch the likely next route or data on hover or idle — only for cheap requests.
