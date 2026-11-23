# RabbitMQ Entrypoint

Path: `internal/entrypoints/consumer/rabbit/{domain}/{module}/` — context `consumer` for broker events (`modules/gosdk-github/structure.md`, «Entrypoint Layer»; reference example — `examples/tariff/internal/entrypoints/consumer/rabbit/billing/tariff/`).

Package: `github.com/exgamer/gosdk-rabbit-core` (as in the reference example's `go.mod`)

## Rules

- **Directory structure** must contain the root `internal/entrypoints/` and the segment `rabbit/`; missing either — tag `file-wrong-location`:
  - wrong root (e.g. `entrypoint/consumer/` instead of `internal/entrypoints/{context}/rabbit/`)
  - no `rabbit/` segment in the path
  - flat structure `consumer/{module}/` without `rabbit/` and `{context}/`
- General consumer rules (thin, idempotent, payload via DTO, transient error — retry, permanent — record, topology at startup) — `../../../backend/patterns/async.md`, «Consumer».
- RabbitMQ only via `gosdk-rabbit-core`, no direct client
- Each consumer — a separate struct in its own file `{module}_consumer.go`; a file named just `consumer.go` (no module prefix) — tag `file-wrong-location`
- Consumers are registered only via `consumer_registry.go` with a `GetConsumers` function
- `nil` = ACK, `error` = retry; no explicit `msg.Ack()` / `msg.Nack()` (tag `rabbit-manual-ack`, checked by `gocheck`). rabbit-core ≥ v1.2.0, by default (`ActionRetry`): an error or panic — a copy into `<queue>.retry.<pause>` (5 s, 30 s, 2 min, 10 min, 30 min), after 5 retries — `<queue>.dlq` (`x-sdk-*` headers), no own retry queue or attempt counter; a queue with its own `x-dead-letter-exchange` keeps the service's DLX policy (plain Nack, `NoRequeueOnNack` decides), the SDK does not touch it; delivery is at-least-once — the handler is idempotent. Older — Nack with endless requeue without a pause: retries and parking — the service's DLX (reference example `consumer_registry.go`)
- Payload deserialization error and an empty mandatory field are permanent: to the tracker (`errorreporter.CaptureError` with the message ID) and `nil` (ACK), not `error` (else it repeats forever); a silent ACK without the tracker loses the message without a trace (`../../../backend/patterns/async.md`, «Consumer»; `../../conventions.md` item 19)
- Payload model — unexported — language [#unexported-by-default](../../../go/conventions.md#unexported-by-default)

## Consumer

```go
// parkingDeactivatedMessage Handbook event handbook.parking.deactivated
type parkingDeactivatedMessage struct {
	ParkingID uint `json:"parking_id"`
}

func NewConsumer(deactivateParkingTariffsCommand *tariffdomain.DeactivateParkingTariffsCommand) *Consumer {
	return &Consumer{
		deactivateParkingTariffsCommand: deactivateParkingTariffsCommand,
	}
}

type Consumer struct {
	deactivateParkingTariffsCommand *tariffdomain.DeactivateParkingTariffsCommand
}

// Consume A broken payload is not fixed by retry — to the tracker and ACK; transient error — NACK
func (c *Consumer) Consume(ctx context.Context, msg *message.Message) error {
	var payload parkingDeactivatedMessage

	tags := map[string]string{"component": "tariff_consumer"}

	if err := json.Unmarshal(msg.Payload, &payload); err != nil {
		decodeErr := fmt.Errorf("decode handbook.parking.deactivated failed (message_uuid=%s): %w", msg.UUID, err)
		errorreporter.CaptureError(ctx, decodeErr, tags)

		return nil
	}

	if payload.ParkingID == 0 {
		payloadErr := fmt.Errorf("handbook.parking.deactivated without parking_id (message_uuid=%s)", msg.UUID)
		errorreporter.CaptureError(ctx, payloadErr, tags)

		return nil
	}

	return c.deactivateParkingTariffsCommand.Exec(ctx, payload.ParkingID)
}
```

A state transition (deactivate tariffs) — its own domain Command (`../../../backend/architecture/entity.md`, «State transition»), not a service method. Reference example — `examples/tariff/internal/entrypoints/consumer/rabbit/billing/tariff/tariff_consumer.go` (also the attempt limit: on the last one — to the tracker and ACK).

## consumer_registry.go

Argument order — as in the SDK: `NewConsumerTopicDurableConfig(consumerTag, routingKey, exchange, queue string, prefetchCnt int)` (`sdk/reference/github/gosdk-rabbit-core.md`). Needing `NoRequeueOnNack` and queue DLX arguments — `config.NewConsumerByConfigs(...)` instead of the preset, as in the reference example `examples/tariff/internal/entrypoints/consumer/rabbit/billing/tariff/consumer_registry.go`.

```go
func GetConsumers(consumer *Consumer) []config.HandlerRegister {
	return []config.HandlerRegister{
		{
			Handler: consumer.Consume,
			Config: config.NewConsumerTopicDurableConfig(
				"catalog-product-consumer", // consumer tag, unique name
				"catalog.product.*",        // routing key, wildcards supported
				"catalog-exchange",         // publisher's exchange
				"catalog-product-queue",    // the service's own queue
				10,                         // prefetch
			),
		},
	}
}
```

## Registration in module.go

```go
reg, err := rabbitDI.GetRabbitConsumersRegistry(a.Container)
if err != nil {
	return err
}

reg.RegisterMultipleHandler(consumer.GetConsumers(consumersFactory.ProductConsumer))
```

## Publisher

```go
// module bootstrap: publisher — by the definition from infrastructure/rabbit/{domain}/{module}/publisher_definition.go
publishersRegistry, err := rabbitDI.GetRabbitPublishersRegistry(a.Container)
if err != nil {
	return err
}

// definition — config.NewPublisherDefinition(name, config.NewPublisherTopicDurableConfig(exchange)...)
if err := publishersRegistry.Register(outboxrabbit.NewPublisherDefinition()); err != nil {
	return err
}

publisher, err := publishersRegistry.Get(outboxrabbit.PublisherName) // *rabbitmq.Publisher
if err != nil {
	return err
}

rabbitPublisher := outboxrabbit.NewPublisher(publisher) // adapter, implements the domain port

// adapter: first argument — routing key (topic), payload — any (SDK marshaler)
err = p.publisher.PublishWithMetaDataCtx(ctx, event.RoutingKey, metadata, entityToMessage(event))
```

API — `sdk/reference/github/gosdk-rabbit-core.md` (`PublisherRegistry.Register`/`Get`, `Publisher.Publish(topic string, payload any)`, `PublishWithMetaData`, ≥ v1.2.0 — `…Ctx` variants and `PublishDelayed…`); no `GetPublisher()` in the SDK. Reference example — `examples/tariff/internal/infrastructure/rabbit/billing/outboxtariffevent/{publisher,publisher_definition}.go`, registration — `examples/tariff/internal/console/bootstrap/billing/outboxtariffevent/module.go` (console) and `examples/tariff/internal/app/bootstrap/billing/tariff/module.go` (server).

- **Publish with a timeout** — rabbit-core ≥ v1.2.0: `PublishCtx`/`PublishWithMetaDataCtx`/`PublishBatch…Ctx` with `context.WithTimeout` (reference example — `publisher.go`, `publishTimeout` 5 s); the `…Ctx` methods also put `correlation_id` from `ctx` into the metadata (methods without `ctx` do not). Older — the wait for broker confirmation (`ConfirmDelivery`) is unbounded: the adapter bounds it with `context.WithTimeout` + `select` around a goroutine with the SDK call (result and panic — into a channel; an exception to `modules/go/conventions.md` item 10, `#goroutine-lifecycle`), else a hung broker holds the HTTP request and the retry run (`external-call-without-timeout`).
- **Delayed message** (retry later, a deferred step) — rabbit-core ≥ v1.2.0: `PublishDelayed…` (1 s – 24 h; a queue `<exchange>.delay.<delay>` per distinct delay — a few fixed delays, not a computed one), not an own TTL queue; older — own TTL+DLX queue declared in bootstrap («Topology declaration without a consumer»).
- **Adapter name** — by its file: `Publisher` in `publisher.go` (`conventions.md`, item 14); the package path (`infrastructure/rabbit/{domain}/{module}`) tells it from the domain interface `Publisher` and the SDK type.
- **Wrapper for the sake of a wrapper** — an infra type (`RetryScheduler`, `XxxPublisher`, etc.) adding nothing over `*rabbitmq.Publisher.Publish(...)` but a fixed routing key is a normal Adapter (the domain must not know the routing key). Another wrapper layer without new logic over such an adapter — tag `rabbit-wrapper-over-adapter`, rethink the structure

## Topology declaration without a consumer

For queues intentionally without a reader in this service (TTL/DLX retry queue, dead-letter buffer, etc.) — **do not open your own `amqp.Dial` connection** (bypasses the kernel, invisible in the app's connection graph) — tag `rabbit-own-connection`.

```go
// bad — own connection bypassing the SDK
conn, err := amqp.Dial(fmt.Sprintf("amqp://%s:%s@%s:%s%s", cfg.User, cfg.Pass, cfg.Host, cfg.Port, cfg.VHost))
defer conn.Close()
ch, err := conn.Channel()
...

// good — reuse the kernel connection (gosdk-rabbit-core >= v1.0.5)
conn, err := rabbitDI.GetRabbitConnection(a.Container)
if err != nil {
	return err
}

err = rabbitmq.DeclareTopology(conn, func(ch *amqp.Channel) error {
	if err := ch.ExchangeDeclare(...); err != nil {
		return err
	}

	_, declareErr := ch.QueueDeclare(...)

	return declareErr
})
```

Such topology declaration (exchange/queue/binding without an own consumer) is one-time startup setup, not a repository operation; the caller and the declaration function belong to **Bootstrap**, not Infrastructure, even with other rabbit infra files nearby (`publisher.go`, `retry_scheduler.go`). Such code in `internal/infrastructure/rabbit/{domain}/{module}/` — tag `rabbit-topology-in-infrastructure`; place it next to the single caller `Setup`/`module.go` in `internal/app/bootstrap/{module}/`.

Queue arguments (`x-message-ttl`, `x-dead-letter-exchange`, `x-max-length`) are fixed when the queue is first declared: a changed value (a TTL from env) makes the next declaration fail with `PRECONDITION_FAILED`, the service does not start. Change them only by recreating the queue (drain it first) or by a broker policy; a setting that feeds an argument says so in the README and `.env.example`.

## Custom Marshaler

`DefaultMarshaler` does not fit (e.g. non-string AMQP headers like `x-death` from a Dead Letter Exchange) — **do not write your own `amqpdriver.Marshaler` in each consumer**. rabbit-core ≥ v1.2.0 — the `NewConsumer*Config`/`NewConsumerByConfigs` helpers already set `DeathTolerantMarshaler`; older, from v1.0.5:

```go
cfg = append(cfg, config.WithCustomMarshaler(marshaler.DeathTolerantMarshaler{}))
```

Own `amqpdriver.Marshaler` implementation with `gosdk-rabbit-core >= v1.0.5` — tag `sdk-reimplemented`; on SDK below v1.0.5 — one implementation in the project's `pkg/` from the first occurrence, not in a consumer; copies in consumers — tag `infra-logic-duplicated` (level — tag catalog). Special case of «Technical mechanics — as a component» (`core/principles.md`), `../../conventions.md`, item 22.
