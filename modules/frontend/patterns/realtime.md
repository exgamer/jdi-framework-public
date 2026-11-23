# Real time

Live updates from the server: WebSocket, Server-Sent Events, polling. A tag's finding level — `review-tags.md`.

---

## <a id="choose"></a>Transport

| Need | Transport |
|---|---|
| Updates are rare, a delay of tens of seconds is fine | polling with the query layer's refetch interval, paused in a hidden tab |
| Server → client only (notifications, list changes) | SSE |
| Both directions, presence, collaborative editing | WebSocket |

## <a id="connection"></a>Connection

- One connection per tab, owned by one module (`shared/realtime`), not one per component.
- Authenticated by a cookie or a short-lived ticket from the API, not a long-lived token in the URL (`token-in-url`).
- Reconnect with exponential backoff and jitter; after reconnect — refetch what could be missed (invalidate the affected keys), events are not assumed to be complete.
- Closed on logout and when the last subscriber unmounts (`subscription-leak`, `state-not-reset-on-logout`).
- Subscriptions by topic (`project:ABC`) — subscribed when the screen opens, unsubscribed when it closes.

## <a id="merge"></a>Merging events into the cache

- An event updates the **query cache** (the item and the lists that contain it) or invalidates it; it does not write into a separate store copy (`server-state-in-client-store`).
- Events carry a version or `updatedAt`; an older event than the cached value is ignored.
- The user's own change arriving back as an event — deduplicated (by request id, origin tab or version), not applied twice and no second refetch, also when the event comes after the mutation's own refresh (`realtime-own-change-reapplied`).
- A change by another user to a record the user is editing — a notice ("changed by X — reload"), not a silent overwrite of the user's input.
- An event payload is data from the server, validated like any response; HTML in it is not rendered raw (`unsafe-html-render`).

## <a id="presence"></a>Presence and notifications

- Presence (who is viewing) — throttled heartbeats; disappears on disconnect by a server timeout.
- In-app notifications: unread count from the server, marked read by an explicit action; browser notifications — only after the user's permission request from a clear UI action.
