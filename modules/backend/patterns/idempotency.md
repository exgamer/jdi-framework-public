# Idempotency and retries

- **Incoming webhooks/callbacks** (payment providers, hardware) are idempotent: a repeat of the same event does not create a second record or change status again. Key — external event/transaction ID + a unique index in the DB.
- **A consumer** processes a message so that redelivery is safe (at-least-once).
- **Status transition** — model method + conditional UPDATE (`WHERE status = :expected`), not a status check in the service; a final status is not overwritten (`architecture/entity.md`, «State transition»).
- **Outgoing retries**, including **a GET retry** after a response timeout — slot `patterns` (`code-external-calls`), `#retries`.
