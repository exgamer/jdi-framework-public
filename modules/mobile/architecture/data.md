# Network, offline and sync

How a mobile app talks to the server and works without a network. The stack form (HTTP library, DB library) — the stack's slots. A tag's finding level — `review-tags.md`. Transport security — `security.md#measures`.

---

## <a id="api-client"></a>One API client

One client, its parts, typed error kinds, endpoints from the contract — slot `patterns` (`code-client`), `#api-client`. App form — the client also sends the app version and platform headers.

- Any modern client fits (OkHttp/Retrofit, Ktor, `URLSession` with `async`/`await`, `dio`, `fetch`); REST and GraphQL follow the same rules. GraphQL — persisted or named operations, a normalized cache as the source of truth with the same offline rules.
- HTTP caching headers (`Cache-Control`, `ETag`) are honored by the client cache for public and rarely changed data.
- A direct HTTP call past the client (`mobile-api-client-bypassed`).
- Every request sends the app version and platform (`X-App-Version`, `User-Agent`). The server needs them for forced update and for old-version support (`patterns/updates.md`).
- An unknown enum value or an extra field in a response does not crash the app. Map it to an "unknown" case: the server ships new values before old apps die.

## <a id="timeouts"></a>Timeouts, retries, cancellation

Timeout on every call, retries only of an idempotent call on a transient error with backoff and jitter, `Retry-After`, one idempotency key per user action — slot `patterns` (`code-external-calls`), `#timeouts`, `#retries` (`external-call-without-timeout`). App defaults:

| Setting | Rule |
|---|---|
| Connect timeout | 10–15 s |
| Read/request timeout | 15–30 s; uploads — by size, with progress |
| Retry | 2–3 attempts |
| Cancellation | a request of a screen is cancelled when its scope ends (screen closed, query changed) (`network-not-cancelled`) |

- Network state checks are hints, not truth: send the request and handle the failure. "Connected to Wi-Fi" does not mean the server is reachable.

## <a id="auth-refresh"></a>Token refresh

- Single-flight refresh, refresh failure → session end, network error → keep the session — slot `patterns` (`code-client`), `#auth-refresh`; the app's reset list — `architecture/lifecycle.md#session-reset`.
- Access token — short-lived, in memory or secure storage. Refresh token — only in Keychain/Keystore (`security.md#measures`).
- A second 401 handler outside the client or parallel refreshes — `mobile-api-client-bypassed`.

```kotlin
// bad: each request refreshes on its own — N refreshes, the refresh token is rotated N times, the session breaks
// good: one Mutex/actor in the authenticator; others wait and reuse the new token
```

## <a id="offline"></a>Offline-first

Offline behavior per screen is decided in the design — slot `patterns` (`code-client`), `#offline-queue` (`offline-unhandled`).

- **One source of truth** — the local DB. The UI observes the DB. The network refreshes the DB and does not write to the UI directly.
- Cache policy per entity: how stale data may be shown, when to refresh (open, pull, push, interval). Show the age of stale data where it matters (balances, prices).
- Local DB schema — versioned migrations, tested from every released schema version. A destructive migration ("drop and recreate") loses unsent changes — forbidden while the outbox has items.
- User data in the DB is cleared at logout (`architecture/lifecycle.md#session-reset`). Personal data on disk — encrypted (`security.md#measures`).

## <a id="outbox"></a>Change queue (outbox)

- Queue item, order, pending and failed states, permanent vs temporary errors, local ids — slot `patterns` (`code-client`), `#offline-queue`.
- The queue is sent by a background job with network constraints (`WorkManager`, `BGTaskScheduler`, `workmanager` for Flutter). It survives process death and reboot.

## <a id="conflicts"></a>Conflicts

An edit conflict (device vs server, two devices) is resolved by an explicit rule written in the design (`sync-conflict-unhandled`):

| Strategy | When |
|---|---|
| Version check (`version`/`ETag` + `If-Match`, server returns 409/412) | default for user-edited records; the user sees both versions or the newer one with a notice |
| Field-level merge | forms with independent fields (profile) |
| Server wins | server-owned data (status, balance, price) |
| Last write wins by server time | low-value data (preferences, read marks) — stated in the design |
| Append-only / CRDT | counters, collaborative text, lists edited on many devices |

- Device time is not trusted for ordering: the user can change it. Use server time or versions.
- Deletes — tombstones synced like other changes. Otherwise a deleted item comes back from another device.
- Delta sync — by a server cursor (`updated_since` token), not by device time.

## <a id="list-in-one-request"></a>Lists in one request

- A list and the data its items show come in one request, or one request by a set of ids — not a network call per item in a loop (`external-call-in-loop`; general rule — slot `patterns` (`code-external-calls`), `#batch`); the API returns items only one by one — a batch endpoint asked from the backend, until then bounded parallelism and the local cache; local DB writes of many rows — one transaction or batch insert. A candidate line (`lint/greps.json`, `api-call-in-loop`) marks a call in a loop for review.

## <a id="pagination"></a>Lists from the network

- Cursor pagination for feeds and changing sets; page size has a server maximum.
- A page cache in the DB (Paging 3 `RemoteMediator`, own cursor table) keeps the list on rotation, process death and offline.
- Refresh replaces the first page without losing the scroll position. Details — `patterns/lists.md`.
