# Reverse proxy and static web client

nginx (or Caddy, Traefik, an ingress controller, a CDN) in front of a service or serving a web client build. Examples — nginx; other servers — the same rules. Security headers — `security.md#headers`. A tag's finding level — `review-tags.md`.

---

## <a id="cache"></a>Caching

- Hashed assets (`/assets/app.3f9c1a.js`): `Cache-Control: public, max-age=31536000, immutable` (`static-cache-misconfigured`).
- Entry files (`index.html`, `config.json`, service worker `sw.js`, `manifest.webmanifest`): `Cache-Control: no-cache` (revalidate every time). A long-cached `index.html` keeps users on the old version with deleted assets.
- Compression: gzip (and brotli where the module exists) for text types; precompressed files (`gzip_static on`) when the build makes them.
- API responses through the proxy — no caching by the proxy unless designed; never cache responses with `Authorization` or a session cookie.

## <a id="spa"></a>SPA fallback

- Page routes fall back to `index.html`; a request for a missing file with an extension, or under `/assets/` or `/api/`, gets 404 (`spa-fallback-misconfigured`). Else a missing chunk returns HTML with 200, and the client fails with a parse error instead of reloading.

```nginx
# good
server {
  listen 8080;
  root /usr/share/nginx/html;
  server_tokens off;
  include /etc/nginx/snippets/security-headers.conf;   # HSTS, nosniff, Referrer-Policy, CSP — with `always`

  location /assets/ {
    try_files $uri =404;
    include /etc/nginx/snippets/security-headers.conf; # add_header here drops the server-level ones
    add_header Cache-Control "public, max-age=31536000, immutable" always;
  }
  location ~* \.[a-z0-9]+$ { try_files $uri =404; }
  location / {
    try_files $uri /index.html;
    include /etc/nginx/snippets/security-headers.conf;
    add_header Cache-Control "no-cache" always;
  }
}
```

```nginx
# bad
location / {
  try_files $uri $uri/ /index.html;   # a missing /assets/x.js → index.html with 200
  expires 30d;                        # index.html cached for a month
}
```

## <a id="edge"></a>Edge

The edge — the reverse proxy, gateway, ingress or CDN that receives internet traffic. Each item — once at the edge, for every public route; the tags — `review-tags.md`, `security.md#catalog`.

- Rate limits on public routes, keyed by client IP from the trusted header; tighter ones on login and other abuse-prone routes (`edge-limits-missing`; a guessable value in the service — server direction `missing-rate-limiting`).
- Request limits: body size (`client_max_body_size`) matches the API limit; timeouts set explicitly (`proxy_connect_timeout`, `proxy_read_timeout`, client header and body timeouts) and above the service's own timeout (`edge-limits-missing`).
- Security headers and HSTS on every response, errors included — `security.md#headers` (`proxy-security-headers-missing`).
- CORS is decided in one place: the service or the edge, not both. Two `Access-Control-Allow-Origin` headers fail in the browser; an edge rule can widen the service's policy (`cors-set-twice`). Permissive values — server direction `cors-misconfigured`.
- TLS terminates at the edge with TLS 1.2+ (`security.md#tls`, `weak-tls-config`); HTTP redirects to HTTPS with 301.
- Admin, metrics, health and debug ports and paths are not routed from the internet (`admin-surface-exposed`, `security.md#network`).

## <a id="proxying"></a>Proxying to a service

- `proxy_set_header Host`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Request-ID` (`$request_id` when absent); the service trusts forwarded headers only from the proxy's address range.
- WebSocket / SSE routes: `proxy_http_version 1.1`, `Upgrade`/`Connection` headers, a long read timeout, buffering off for SSE.
- A `^~` prefix location stops the regex search: a regex location for paths under it (`location ~ ^/api/.+/stream$` inside `location ^~ /api/`) is nested in it, at server level it is never reached; `nginx -T` and a `curl` per route confirm the match.
- Upstream health: passive (`max_fails`) or the platform's readiness; no proxying to a fixed pod IP.

## <a id="checks"></a>Checks

- `nginx -t` in CI on the final config (`patterns/ci.md#local-check`).
- After deploy: `curl -sI` on `/`, a hashed asset, a missing asset and a deep page route — the expected status and `Cache-Control` on each.
