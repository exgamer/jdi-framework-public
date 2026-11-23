# SEO

Only for **public indexed pages** (a marketing site, a catalog, public issue pages). An app behind login (a tracker, an admin panel) — `noindex` as a whole and nothing else from this file. A tag's finding level — `review-tags.md`.

---

- <a id="meta"></a>A new public page sets title, description, canonical URL, Open Graph tags — via the framework's head mechanism, per locale (`seo-missing`).
- Rendered on the server (SSR/SSG) when it must be indexed; the content is in the initial HTML, not loaded after.
- Semantic markup: one `h1`, headings in order, `alt` on images, real links (`a href`) for navigation.
- <a id="spa-route"></a>A route switched to client-only rendering — in the same change: `X-Robots-Tag: noindex` (or meta robots) and excluded from the sitemap.
- Locales: `hreflang` alternates; a locale is part of the URL, not only a cookie.
- Structured data (JSON-LD) — where the project uses it, kept in sync with visible content.
- Status codes: a missing record — a real 404 from the server render, a moved page — a 301, not a client-side redirect.
