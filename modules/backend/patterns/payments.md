# Payments and gateway callbacks

Any payment path — callback handler, payment/refund workflow, payment event consumer. Review checks each item explicitly and writes it to the report, even with no violations (`approaches/process/review.md` item 6).

| Rule | Why | Tag |
|---|---|---|
| **Idempotency** by (provider, external transaction id) or external event id: a unique index in the DB, a repeat returns the previous result, not a second record (`idempotency.md`) | a repeated or parallel gateway callback = double charge | `missing-idempotency` |
| **The callback signature is checked before any state change**, per this gateway's protocol; constant-time comparison | status and amount from an unsigned body — someone else's payment "goes through" | `unverified-webhook` |
| **Amount, currency, status — from the server**: checked against the order/session, not taken from the request as truth | amount spoofing in the callback | `broken-access-control` |
| **Status transition — conditional** (`WHERE status = :expected`) or under a lock; a final status is not overwritten (`concurrency.md`, `race-on-status`) | two callbacks in a row, a refund on top of a payment | `race-on-status` |
| **The charged amount — from a signed callback or our own record**, not from an unsigned poll response of the partner; the polled amount is checked against the hold, a mismatch — manual review | a spoofed or buggy poll answer charges a different sum | `broken-access-control` |
| **A retry with the same idempotency key carries the same amount**, fixed in our record before the bank call; the intended capture and the final charged amount — two fields, not one overwritten | a retry with a recomputed amount = a different charge under one key | `missing-idempotency` |
| **A partner callback has a deadline**: the answer deadline counts from receiving the request (server read and write timeouts below it); past the deadline the action is retried by our side (recapture by the idempotency key), not left half-done | the partner times out and retries while we still charge | — |
| **A callback never delivered** (all partner attempts failed) is found by a scheduled job — records still waiting past the window go to `needs_review`, not forever pending | the money moved, our state never learned of it | `status-without-consumer` |
| **Gateway responses are not cached if they are errors**; cache only successful responses | a cached failure is served to the gateway forever | `cache-stores-errors` |
| **Side effects after the payment is committed** — via outbox and a separate handler, not fire-and-forget after INSERT (`outbox.md`, `async.md`) | the process crashed — the event recipient never learned of the payment, no receipt | `side-effect-without-outbox` |
| **A payment without a related entity** (`0` or empty parent record id) is cut off before the write | FK violation and 500 on the callback | `payment-without-parent` |
| **Every new payment status has a consumer** — cron, consumer, workflow transition; show it in the MR (`approaches/process/impact-analysis.md`) | a status without a handler — a dead end forever | `status-without-consumer` |
| **A sibling gateway is not a silent template**: a new gateway is checked against the project's working gateways for signature, cache, scope; a divergence is almost always a copy bug | the second gateway was copied before the check was added to the first | — |
| **Gateway secrets** — from config/vault; in the DB — encrypted; never in logs or shared Redis (`security.md`, `patterns/cache.md`) | Redis access = forged callbacks | `hardcoded-secret`, `sensitive-data-in-logs`, `secret-in-shared-cache` |
| **A test for every payment scenario** — e2e (layout — slot `structure.tests`), including a repeated callback and a callback with a wrong signature (`approaches/process/testing.md`) | a payment path without a test — a legitimate review comment | — |

Sensitive area "money" in `design.md` → `/jdi-security design` is mandatory (`approaches/process/security.md`): threats and measures from the table go into `threats.md` as `Th*` rows, the developer implements them as done criteria.
