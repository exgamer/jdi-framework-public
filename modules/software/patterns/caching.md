# Caching principles

Any cache — server (Redis, in-process), client (query cache, storage), mobile app (disk, memory), CLI. Server form (cache-aside inline, key format with the service prefix, Redis tools) — slot `patterns` (`cache`); a web client's query cache — slot `architecture` (`web-data`). A new cache needs approval before code (`approaches/process/planning.md`, «Approval before code», «Performance»). A finding's level with a tag — in the tag catalog (slot `review.tags`).

---

## <a id="when"></a>Only after a measured cost

- Cache only a read whose cost is measured or a hot path with a budget (`performance.md#hot-paths`). A cache makes stale data and invalidation bugs possible; it is not free.
- A slow source is fixed first (an index, a batch call, less data); the cache comes after.

## <a id="contract"></a>Every cache has

- **An owner** — one module writes and invalidates it.
- **A key with everything the value depends on**: entity id, user or tenant, language, format version, filters (tag `cache-key-incomplete`). The value format changed — a new version in the key or a flush on rollout.
- **Invalidation on write and a TTL** (tag `cache-without-invalidation`). A TTL only — only for data changed outside the app (`#invalidation`).
- **A size limit** for a cache in memory or on a device: entry count or bytes, with eviction.

## <a id="invalidation"></a>Invalidation on write

- The scenario that changes the data invalidates the cache in the same flow, after the change is saved. Not "the TTL will catch up".
- A change made outside the app (another service, an admin tool) — an event or a short TTL; written next to the cache.

## <a id="staleness"></a>Stale data — decided per use

- How stale a value may be is decided for each use and written next to the cache: prices in a cart — no; a catalog list — minutes. A read that must be fresh (payment, permission check) skips the cache.

## <a id="failure"></a>Cache failure

- A cache error falls back to the source and is reported; the scenario does not fail because of the cache.
- An error of the source is not cached; "not found" is cached only on purpose and with a short TTL (tag `cache-stores-errors`).

## <a id="data"></a>What may be cached

- No secrets in a shared cache (server — slot `security`, `secret-in-shared-cache`).
- One user's data in a cache shared by users — only with the user in the key; a response that depends on permissions — with the permission scope in the key.
- A client or device cache with user data is cleared on logout and user switch (`client.md#session-reset`).
