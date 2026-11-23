# github.com/exgamer/gosdk-kafka-core v1.2.0

## `github.com/exgamer/gosdk-kafka-core/pkg/app`

- Constants: `KafkaKernelName`
- `type ConsumersRegistry struct`
  - `func NewConsumersRegistry() *ConsumersRegistry`
  - `func (r *ConsumersRegistry) List() []config.HandlerRegister`
  - `func (r *ConsumersRegistry) RegisterHandler(h config.HandlerRegister)`
  - `func (r *ConsumersRegistry) RegisterMultipleHandler(list []config.HandlerRegister)`
- `type KafkaKernel struct`
  - `func NewKafkaKernel() *KafkaKernel`
  - `func (k *KafkaKernel) EnableConsumer() *KafkaKernel`
  - `func (k *KafkaKernel) EnablePublisher() *KafkaKernel`
  - `func (k *KafkaKernel) Init(a *app.App) error`
  - `func (k *KafkaKernel) Name() string`
  - `func (k *KafkaKernel) Start(a *app.App) error`
  - `func (k *KafkaKernel) Stop(ctx context.Context) error` — Stop — штатная остановка: прекратить приём сообщений, дождаться текущих handler-ов в пределах ctx, затем закрыть publisher-ы (handler-ы могли публиковать) и subscriber-ов. Если ctx истёк раньше — закрытие всё равно запус…
- `type PublisherRegistry struct`
  - `func NewPublisherRegistry(cfg *config.KafkaConfig) *PublisherRegistry`
  - `func (r *PublisherRegistry) Close() error`
  - `func (r *PublisherRegistry) Get(name string) (*kafkamq.Publisher, error)`
  - `func (r *PublisherRegistry) Register(def config.PublisherDefinition) error` — Register — вызывается разработчиком в модуле (без конфига брокеров!)
  - `func (r *PublisherRegistry) RegisterMultiple(list []config.PublisherDefinition) error`

## `github.com/exgamer/gosdk-kafka-core/pkg/config`

- `type ConsumeConfig struct`
- `type ConsumerOption …`
  - `func NewConsumerFromNewestConfig(consumerGroup string) []ConsumerOption` — NewConsumerFromNewestConfig - консьюмер читает только новые сообщения, историю топика не забирает (полезно для "живых" событий/метрик, где нет смысла разгребать бэклог).
  - `func NewConsumerFromOldestConfig(consumerGroup string) []ConsumerOption` — NewConsumerFromOldestConfig - консьюмер читает с начала топика при отсутствии закоммиченного offset (аналог "durable" консьюмера в очередях: ничего не теряется).
  - `func NewConsumerGroupConfig(consumerGroup string, offsetInitial int64) []ConsumerOption` — NewConsumerGroupConfig - дефолтный конфиг консьюмера с consumer group и заданным начальным offset (используется только при отсутствии закоммиченного offset для группы).
  - `func WithConsumerBrokers(brokers []string) ConsumerOption` — WithConsumerBrokers - переопределяет список брокеров (по умолчанию берётся из KafkaConfig)
  - `func WithConsumerGroup(group string) ConsumerOption` — WithConsumerGroup - consumer group; если не задан, консьюмер читает все партиции топика без учёта group-committed offset.
  - `func WithConsumerSaramaConfig(cfg *sarama.Config) ConsumerOption` — WithConsumerSaramaConfig - полная замена sarama.Config для subscriber-а (offset initial, TLS, session timeout и т.п.)
  - `func WithCustomUnmarshaler(u kafka.Unmarshaler) ConsumerOption` — WithCustomUnmarshaler - анмаршалинг через произвольную реализацию kafka.Unmarshaler
  - `func WithInitializeTopicDetails(td *sarama.TopicDetail) ConsumerOption` — WithInitializeTopicDetails - топик будет создан (если не существует) при вызове Consumer.SubscribeInitialize/SubscribeInitializeWithContext.
  - `func WithNackResendSleep(d time.Duration) ConsumerOption` — WithNackResendSleep - пауза перед повторной доставкой сообщения после Nack
  - `func WithOTELConsumer(enabled bool) ConsumerOption` — WithOTELConsumer - включает/выключает OpenTelemetry трейсинг для consumer-а
  - `func WithReconnectRetrySleep(d time.Duration) ConsumerOption` — WithReconnectRetrySleep - пауза перед реконнектом консьюмера после обрыва
  - `func WithUnmarshaler(u kafka.DefaultMarshaler) ConsumerOption` — WithUnmarshaler - конфиг для анмаршалинга сообщений
- `type Handler …`
- `type HandlerRegister struct`
- `type KafkaConfig struct` — KafkaConfig Данные для соединения с Kafka
  - `func InitKafkaConfig() (*KafkaConfig, error)` — InitKafkaConfig Инициализация конфига
  - `func (c KafkaConfig) BrokersList() []string` — BrokersList - разбирает Brokers (через запятую) в слайс адресов для sarama/watermill-kafka.
- `type PublisherDefinition struct`
  - `func NewPublisherDefinition(name string, cfg ...PublisherOption) PublisherDefinition`
- `type PublisherOption …`
  - `func NewPublisherConfig() []PublisherOption` — NewPublisherConfig - дефолтный конфиг publisher-а (JSON payload + UUID header, без partition key). Топик передаётся на каждый Publish() отдельно (см. Publisher.Publish).
  - `func NewPublisherWithPartitioningConfig(generateKey kafka.GeneratePartitionKey) []PublisherOption` — NewPublisherWithPartitioningConfig - publisher с явным partition key. Важно для сохранения порядка сообщений в рамках одного ключа (например aggregate id) — без ключа Kafka размазывает сообщения по партициям round-robin.
  - `func WithCustomMarshaler(m kafka.Marshaler) PublisherOption` — WithCustomMarshaler - конфиг для маршалинга сообщений через произвольную реализацию kafka.Marshaler (в отличие от WithMarshaler, принимающего только конкретный тип kafka.DefaultMarshaler)
  - `func WithMarshaler(m kafka.DefaultMarshaler) PublisherOption` — WithMarshaler - конфиг для маршалинга сообщений (дефолтный JSON/byte marshaler watermill-kafka)
  - `func WithOTELPublisher(enabled bool) PublisherOption` — WithOTELPublisher - включает/выключает OpenTelemetry трейсинг для publisher-а
  - `func WithPartitioningMarshaler(generateKey kafka.GeneratePartitionKey) PublisherOption` — WithPartitioningMarshaler - публикация с явным partition key (важно для сохранения порядка сообщений в рамках одного ключа, например agregate id).
  - `func WithPublisherBrokers(brokers []string) PublisherOption` — WithPublisherBrokers - переопределяет список брокеров (по умолчанию берётся из KafkaConfig)
  - `func WithPublisherSaramaConfig(cfg *sarama.Config) PublisherOption` — WithPublisherSaramaConfig - полная замена sarama.Config для publisher-а (acks, retries, compression, TLS и т.п.)

## `github.com/exgamer/gosdk-kafka-core/pkg/di`

- `func GetKafkaClient(c *di.Container) (*kafkamq.Consumer, error)` — GetKafkaClient возвращает клиент-консьюмер kafka
- `func GetKafkaConfig(c *di.Container) (*config.KafkaConfig, error)` — GetKafkaConfig возвращает конфиг kernel-а. Нужен, когда требуется декларация топиков без собственного consumer-а или publisher-а — см. kafkamq.DeclareTopics.
- `func GetKafkaConsumersRegistry(c *di.Container) (*app.ConsumersRegistry, error)` — GetKafkaConsumersRegistry возвращает реестр консьюмеров
- `func GetKafkaPublishersRegistry(c *di.Container) (*app.PublisherRegistry, error)` — GetKafkaPublishersRegistry возвращает реестр publishers

## `github.com/exgamer/gosdk-kafka-core/pkg/enums`

- Constants: `OffsetOldest`, `OffsetNewest` — OffsetOldest / OffsetNewest - начальный offset для консьюмера без закоммиченного прогресса (аналог sarama.OffsetOldest/OffsetNewest, вынесен как отдельная константа, чтобы вызывающий код не зависел от sarama напрямую).

## `github.com/exgamer/gosdk-kafka-core/pkg/kafkamq`

- Constants: `MaxHandleAttempts`, `DLTSuffix` — Повторы обработки сообщения внутри консюмера (политика ActionNack).
- Constants: `DLTHeaderOriginalTopic`, `DLTHeaderOriginalPartition`, `DLTHeaderOriginalOffset`, `DLTHeaderConsumerGroup`, `DLTHeaderError`, `DLTHeaderAttempts`, `DLTHeaderFailedAt` — Заголовки, которые SDK добавляет к сообщению в DLT.
- Constants: `CorrelationIDMetadataKey` — CorrelationIDMetadataKey Метаданные (заголовок Kafka) сообщения со сквозным id корреляции.
- `func DLTTopic(topic string) string` — DLTTopic — имя топика недоставленных сообщений для topic.
- `func DeclareTopics(brokers []string, saramaConfig *sarama.Config, specs ...TopicSpec) error` — DeclareTopics открывает ClusterAdmin поверх брокеров kernel-а и создаёт топики — без необходимости поднимать собственный consumer или publisher.
- `type Consumer struct` — Consumer — helper для запуска нескольких подписчиков (handlers).
  - `func NewConsumer(kafkaCfg *config.KafkaConfig) (*Consumer, error)`
  - `func (a *Consumer) Close() error` — Close закрывает всех зарегистрированных subscriber-ов и DLT-продюсеры. В отличие от Rabbit (где subscriber-ы делят общий connection, закрываемый kernel-ом), в Kafka каждый subscriber держит собственный sarama-клиент и до…
  - `func (a *Consumer) Consume(ctx context.Context) error` — Consume — запускает все зарегистрированные handlers и блокируется до остановки.
  - `func (a *Consumer) RegisterHandler(ctx context.Context, handler config.Handler, topic string, cfg ...config.ConsumerOption) error` — RegisterHandler — регистрация одного консьюмера на topic.
  - `func (a *Consumer) RegisterMultipleHandler(ctx context.Context, handlers []config.HandlerRegister) error` — RegisterMultipleHandler — регистрация набора консьюмеров.
  - `func (a *Consumer) RunConsumers(ctx context.Context, handlers []config.HandlerRegister) error` — RunConsumers — удобный метод: регистрирует и запускает Consume. ВАЖНО: передавайте ctx, чтобы можно было остановить обработку и корректно закрыть подписчиков.
  - `func (a *Consumer) WithErrorAction(action ErrorAction) *Consumer` — WithErrorAction — политика при ошибке handler-а.
  - `func (a *Consumer) WithPanicAction(action ErrorAction) *Consumer` — WithPanicAction — политика при panic в handler-е.
  - `func (a *Consumer) WithSentryPayloadLimit(maxBytes int) *Consumer` — WithSentryPayloadLimit — явно включает payload сообщения в событие трекера ошибок: первые maxBytes байт. 0 и меньше — не отправлять (как по умолчанию: в payload бывают персональные данные и секреты). Смысл тот же, что в …
- `type ErrorAction int` — ErrorAction определяет, что делать с сообщением при ошибке/панике.
  - constants: `ActionAck`, `ActionNack`
- `type Publisher struct`
  - `func NewPublisher(kafkaCfg *config.KafkaConfig, cfg ...config.PublisherOption) (*Publisher, error)`
  - `func (p *Publisher) Close() error`
  - `func (p *Publisher) Publish(topic string, payload any) error` — Publish - отправка одного сообщения в topic
  - `func (p *Publisher) PublishBatch(topic string, payloads []any) error`
  - `func (p *Publisher) PublishBatchCtx(ctx context.Context, topic string, payloads []any) error` — PublishBatchCtx - PublishBatch, ограниченный ctx (см. PublishCtx).
  - `func (p *Publisher) PublishBatchWithMetaData(topic string, meta map[string]string, payloads []any) error`
  - `func (p *Publisher) PublishBatchWithMetaDataCtx(ctx context.Context, topic string, meta map[string]string, payloads []any) error` — PublishBatchWithMetaDataCtx - PublishBatchWithMetaData, ограниченный ctx (см. PublishCtx).
  - `func (p *Publisher) PublishCtx(ctx context.Context, topic string, payload any) error` — PublishCtx - Publish, ограниченный ctx: отправка и подтверждение брокера. Если ctx истёк раньше подтверждения - ошибка ctx; сообщение при этом могло дойти. Id корреляции ctx (sdkctx.CorrelationID) уходит в заголовок corr…
  - `func (p *Publisher) PublishWithMetaData(topic string, meta map[string]string, payload any) error`
  - `func (p *Publisher) PublishWithMetaDataCtx(ctx context.Context, topic string, meta map[string]string, payload any) error` — PublishWithMetaDataCtx - PublishWithMetaData, ограниченный ctx (см. PublishCtx).
- `type TopicSpec struct` — TopicSpec - описание топика для декларативного создания через DeclareTopics.

