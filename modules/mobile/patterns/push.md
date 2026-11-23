# Push notifications

Remote and local notifications (APNs, FCM, a vendor SDK on top). A tag's finding level — `review-tags.md`.

---

## <a id="token"></a>Device token

- Register the push token on the server after login and again on every token change (`onNewToken`, `didRegisterForRemoteNotificationsWithDeviceToken` each launch). The token rotates; an old one stops working (`push-handling-broken`).
- The server binds the token to the user and device, not only to the user. One user — many devices.
- Logout unregisters the token on the server before clearing the session (`architecture/lifecycle.md#session-reset`). A logged-out device must not get the previous user's notifications.

## <a id="permission"></a>Permission

- Ask for notification permission in context, after the user sees the value ("notify me when the order ships"), not at first launch (`patterns/permissions.md`).
- Android 13+ needs the runtime `POST_NOTIFICATIONS` permission. iOS — provisional authorization is an option for quiet delivery.
- Denied → the app works; a settings screen shows the state and a link to system settings.

## <a id="payload"></a>Payload

- The payload holds a type, ids and a deep link, not personal data or secrets. It passes through Apple/Google and shows on the lock screen. Sensitive text — a generic title ("New message"); the app loads details after unlock.
- Notification text is localized on the server by the user's locale, or uses localization keys (`loc-key`, `title_loc_key`).
- An unknown notification type from a newer server → a generic notification that opens the app, no crash.
- Silent/data pushes are not guaranteed: iOS throttles them, Android Doze delays them. Use them as hints to sync, not as the only delivery path.

## <a id="tap"></a>Tap handling

- A tap goes through the deep-link router (`patterns/navigation.md#deep-links`) — the same parsing and checks as any link.
- Handle all three states: app killed (cold start from the notification), in background, in foreground (show an in-app banner or update the screen, not a duplicate system notification).
- A notification for another account (multi-account app) switches to that account or asks, not opens it in the current one.

## <a id="channels"></a>Channels and categories

- Android: notification channels per kind (orders, chat, marketing) with the right importance. The user can turn off marketing without losing order updates.
- iOS: categories for actions, thread ids for grouping, interruption level (`time-sensitive` only for truly urgent items).
- Marketing notifications — only with consent where the law requires it (`patterns/privacy.md`).
- Clear a notification when the user reads the item in the app; badge counts come from the server or the local unread count, not a counter that only grows.
