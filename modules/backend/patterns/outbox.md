# Outbox

Guaranteed delivery to an external system/broker together with the business write.

## When

- After a DB write an event/command must be sent out, and loss is unacceptable (session sync, barrier allowlists, payments).
- The external system may be unavailable — redelivery is needed.

## Form (same in both stacks)

1. **Writing the event** — in the transaction of the scenario that makes the business write (workflow or domain Command/service — whoever writes also writes the event): an outbox row — `status` (pending/published/failed/awaiting_retry), event type (routing key), event fields as columns or `payload`, `attempts`, lookup identifiers (`parking_id`, …). A separate table and domain module per event stream (`outbox_{stream}_event`).
2. **Delivery** — a single-domain operation of the outbox module, hence a **domain Command** (`architecture/layers.md`, «Service, Command/Query, Workflow»), not a workflow: one event → publish via the send port (`system.go`/publisher interface) → mark `published`; failure → `attempts + 1`, `awaiting_retry` or `failed` by the limit from config. Already published and exhausted events are not sent — a retry is safe. The first attempt — right after the scenario commits; its failure does not cancel the scenario (the error is reported, the event waits for a retry).
3. Errors are **transient** (network, 5xx, broker unavailable — retry) and **permanent** (no config, broken payload — `failed`, manual handling, no endless retry). The error kind is set by the exception and stated in `@throws`/method docs.
   **Manual handling is an acceptable consumer of the `failed` status** (`approaches/process/impact-analysis.md`, «A new status/value without a consumer») if `design.md`/MR describes how it surfaces: a query (`failed` by event type, a console command or query, who looks and when) and/or an alert (an event to the error tracker — as in the Go reference example, `CaptureSoft` on transition to `failed`; a metric). "Manual handling" without such a description — a status without a consumer (`status-without-consumer`).
4. **Retrying stuck events** — a second domain Command, called by a scheduled console command: in batches, selection with `FOR UPDATE SKIP LOCKED` (`concurrency.md`); a failure of one event — **any**, not only transient (code error, failure to record the attempt) — report and continue, a selection error — stop. A permanent event error moves it to `failed` (item 3), not back into the next batch. Test — "a poison event does not stop the run".

Form reference example (Go, slot `example`): `internal/domains/billing/outboxtariffevent/` (`entity.go`, `enum.go`, `repository.go`, `system.go`, `publish_outbox_tariff_event_command.go`, `retry_outbox_tariff_events_command.go`); writing the event — in the transaction of `workflows/billing/tariff/create_tariff_workflow.go`; console — `entrypoints/system/console/billing/outboxtariffevent/`; the reference example README. PHP — the same layout in the stack's layers (domain Commands, Postgres repository, RabbitMQ publisher, console command); console and consumer rules — slot `sdk.topics`, topics `cli`, `jobs`.

5. **Pause on the partner's `Retry-After`** (429, 503) — a `next_attempt_at` field of the outbox row, the retry selection skips rows before it; not an immediate retry loop.
6. **An event made obsolete by a newer one** (a newer state for the same entity was published) — status `superseded`, not delivered; the retry job skips it.
7. **The delivery result recorded in another module** (the hold module learns the release went through) — via that module's port (`modules.go`), in a separate transaction after the publish, idempotent: a repeat of the result changes nothing.

## Forbidden

- Sending out inside a transaction.
- An own broker connection bypassing the core (`amqp.Dial` next to the kernel — MR!151).
- One outbox table "for everything" with an `if` on event type — a separate outbox per stream.
