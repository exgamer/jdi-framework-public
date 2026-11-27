# github.com/exgamer/gosdk-rabbit-core v1.2.1

## `github.com/exgamer/gosdk-rabbit-core/pkg/app`

- Constants: `RabbitKernelName`
- `type ConsumersRegistry struct`
  - `func NewConsumersRegistry() *ConsumersRegistry`
  - `func (r *ConsumersRegistry) List() []config.HandlerRegister`
  - `func (r *ConsumersRegistry) RegisterHandler(h config.HandlerRegister)`
  - `func (r *ConsumersRegistry) RegisterMultipleHandler(list []config.HandlerRegister)`
- `type PublisherRegistry struct`
  - `func NewPublisherRegistry(connection *amqp.ConnectionWrapper) *PublisherRegistry`
  - `func (r *PublisherRegistry) Close() error`
  - `func (r *PublisherRegistry) Get(name string) (*rabbitmq.Publisher, error)`
  - `func (r *PublisherRegistry) Register(def config.PublisherDefinition) error` — Register — вызывается разработчиком в модуле (без conn!)
  - `func (r *PublisherRegistry) RegisterMultiple(list []config.PublisherDefinition) error`
- `type RabbitKernel struct`
  - `func NewRabbitKernel() *RabbitKernel`
  - `func (k *RabbitKernel) EnableConsumer() *RabbitKernel`
  - `func (k *RabbitKernel) EnablePublisher() *RabbitKernel`
  - `func (k *RabbitKernel) Init(a *app.App) error`
  - `func (k *RabbitKernel) Name() string`
  - `func (k *RabbitKernel) Start(a *app.App) error`
  - `func (k *RabbitKernel) Stop(ctx context.Context) error` — Stop прекращает приём сообщений, ждёт текущие обработчики в пределах ctx, затем закрывает подписчиков, publisher-ы и соединение.

## `github.com/exgamer/gosdk-rabbit-core/pkg/config`

- `type Config …`
  - `func NewConsumerByConfigs(bind amqp.QueueBindConfig, consumer amqp.ConsumeConfig, exchange amqp.ExchangeConfig, queue amqp.QueueConfig) []Config` — NewConsumerByConfigs - возвращает новый конфиг. Marshaler - marshaler.DeathTolerantMarshaler: сообщения, вернувшиеся через DLX (с заголовком x-death, в том числе повторы SDK), разбираются, а не уходят в бесконечный Nack.
  - `func NewConsumerDirectDurableConfig(consumerTag, routingKey, exchange, queue string, prefetchCnt int) []Config` — NewConsumerDirectDurableConfig - дефолтный конфиг для direct консьюмера
  - `func NewConsumerFanoutDurableConfig(consumerTag, routingKey, exchange, queue string, prefetchCnt int) []Config` — NewConsumerFanoutDurableConfig - дефолтный конфиг для fanout консьюмера
  - `func NewConsumerTopicDurableConfig(consumerTag, routingKey, exchange, queue string, prefetchCnt int) []Config` — NewConsumerTopicDurableConfig - дефолтный конфиг для topic консьюмера
  - `func NewPublisherConfig( defaultMarshaller amqp.DefaultMarshaler, publishConfig amqp.PublishConfig, exchangeConfig amqp.ExchangeConfig, topologyBuilder *amqp.DefaultTopologyBuilder, ) []Config` — NewPublisherConfig - дефолтный конфиг для publisher (без биндинга очередей!)
  - `func NewPublisherDirectDurableConfig(exchange string) []Config` — NewPublisherDirectDurableConfig Direct: topic = routing key
  - `func NewPublisherFanoutDurableConfig(exchange string) []Config` — NewPublisherFanoutDurableConfig Fanout: routing key не важен, topic можно игнорировать. Exchange фиксированный.
  - `func NewPublisherTopicDurableConfig(exchange string) []Config` — NewPublisherTopicDurableConfig Topic exchange: topic = routing key (например "orders.paid")
  - `func WithAmqpURI(uri string) Config` — WithAmqpURI - конфиг лоя лобавления ссылки коннект
  - `func WithConnectionConfig(cc amqp.ConnectionConfig) Config` — WithConnectionConfig - полная замена ConnectionConfig (TLS, raw amqp091-go Config, Reconnect)
  - `func WithConsumerConfig(cc amqp.ConsumeConfig) Config` — WithConsumerConfig - для добавление конфига консьюмера
  - `func WithCustomMarshaler(m amqp.Marshaler) Config` — WithCustomMarshaler - конфиг для маршалинга сообщений через произвольную реализацию amqp.Marshaler (в отличие от WithMarshaller, принимающего только конкретный тип amqp.DefaultMarshaler)
  - `func WithExchangeConfig(ec amqp.ExchangeConfig) Config` — WithExchangeConfig - add exchange ExchangeConfig
  - `func WithMarshaller(m amqp.DefaultMarshaler) Config` — WithMarshaller - конфиг для маршалинга сообщений
  - `func WithPublishConfig(pc amqp.PublishConfig) Config` — WithPublishConfig - add publish config PublishConfig
  - `func WithQueueName(q amqp.QueueConfig) Config` — WithQueueName - добавление конфгиа для названия очереди
  - `func WithRoutingKeyBinding(rk amqp.QueueBindConfig) Config` — WithRoutingKeyBinding - добавление конфига для бинда с routing key
  - `func WithTopologyBuilder(tp amqp.TopologyBuilder) Config` — WithTopologyBuilder
- `type ConsumeConfig struct`
- `type Handler …`
- `type HandlerRegister struct`
- `type PublisherConfig struct`
- `type PublisherDefinition struct`
  - `func NewPublisherDefinition(name string, cfg ...Config) PublisherDefinition`
- `type RabbitConfig struct` — RabbitConfig Данные для соединения с RabbitMQ
  - `func InitRabbitConfig() (*RabbitConfig, error)` — InitRabbitConfig Инициализация конфига
  - `func (c RabbitConfig) AmqpURI() string` — AmqpURI - собирает connection string в формате amqp://user:pass@host:port/vhost. Логин и пароль экранируются (символы % # / @ : ? в пароле не ломают разбор), хост IPv6 берётся в скобки. VHost - как и раньше, путь URI: ""…
  - `func (c RabbitConfig) GoString() string` — GoString Конфиг с маской вместо пароля (fmt %#v).
  - `func (c RabbitConfig) MarshalJSON() ([]byte, error)` — MarshalJSON Конфиг в JSON с маской вместо пароля (дамп конфига, лог структурой). Чтение конфига (InitConfig) это не затрагивает: оно только разбирает JSON.
  - `func (c RabbitConfig) String() string` — String Конфиг с маской вместо пароля (fmt %v, %+v, %s).

## `github.com/exgamer/gosdk-rabbit-core/pkg/di`

- `func GetRabbitClient(c *di.Container) (*rabbitmq.Consumer, error)` — GetRabbitClient возвращает клиент rabbit
- `func GetRabbitConnection(c *di.Container) (*amqp.ConnectionWrapper, error)` — GetRabbitConnection возвращает общее соединение kernel-а. Нужно, когда требуется декларация топологии (exchange/queue/bind) без собственного consumer-а или publisher-а — см. rabbitmq.DeclareTopology. Не открывайте отдель…
- `func GetRabbitConsumersRegistry(c *di.Container) (*app.ConsumersRegistry, error)` — GetRabbitConsumersRegistry возвращает клиент регситр консьюмеров
- `func GetRabbitPublishersRegistry(c *di.Container) (*app.PublisherRegistry, error)` — GetRabbitPublishersRegistry возвращает клиент регситр publishers

## `github.com/exgamer/gosdk-rabbit-core/pkg/enums`

- Constants: `DirectExchange`
- Constants: `FanoutExchange`
- Constants: `TopicExchange`

## `github.com/exgamer/gosdk-rabbit-core/pkg/marshaler`

- `type DeathTolerantMarshaler struct` — DeathTolerantMarshaler оборачивает amqp.DefaultMarshaler и не роняет разбор сообщения на нестроковых AMQP-заголовках.
  - `func (m DeathTolerantMarshaler) Unmarshal(amqpMsg stdamqp.Delivery) (*message.Message, error)`

## `github.com/exgamer/gosdk-rabbit-core/pkg/rabbitmq`

- Constants: `MinPublishDelay`, `MaxPublishDelay`, `AttemptHeader`, `LastErrorHeader`, `OriginalQueueHeader`, `ParkingQueueSuffix`
- Constants: `CorrelationIDMetadataKey` — CorrelationIDMetadataKey Метаданные (заголовок AMQP) сообщения со сквозным id корреляции.
- `func DeclareTopology(conn *amqp.ConnectionWrapper, declare func(ch *stdamqp.Channel) error) error` — DeclareTopology открывает канал на уже существующем kernel-соединении (di.GetRabbitConnection) и выполняет в нём declare — без создания собственного consumer-а или publisher-а.
- `func NewAmqpConnection(cfg amqp.ConnectionConfig) (*amqp.ConnectionWrapper, error)` — NewAmqpConnection Соединение с RabbitMQ. Текст ошибки подключения не содержит пароль из AmqpURI.
- `type Consumer struct` — Consumer — helper для запуска нескольких подписчиков (handlers).
  - `func NewAmqpConsumer(conn *amqp.ConnectionWrapper) (*Consumer, error)`
  - `func (a *Consumer) Close(ctx context.Context) error` — Close — остановка: прекращает приём, ждёт текущие обработчики в пределах ctx, затем закрывает подписчиков. Соединение ядра не закрывает. Если ctx истёк раньше - подписчики закрываются сразу (необработанные сообщения брок…
  - `func (a *Consumer) Consume(ctx context.Context) error` — Consume — запускает все зарегистрированные handlers и блокируется до остановки.
  - `func (a *Consumer) RegisterHandler(ctx context.Context, handler config.Handler, cfg ...config.Config) error` — RegisterHandler — регистрация одного консьюмера.
  - `func (a *Consumer) RegisterMultipleHandler(ctx context.Context, handlers []config.HandlerRegister) error` — RegisterMultipleHandler — регистрация набора консьюмеров.
  - `func (a *Consumer) RunConsumers(ctx context.Context, handlers []config.HandlerRegister) error` — RunConsumers — удобный метод: регистрирует и запускает Consume. ВАЖНО: передавайте ctx, чтобы можно было остановить обработку и корректно закрыть соединение.
  - `func (a *Consumer) WithErrorAction(action ErrorAction) *Consumer` — WithErrorAction — политика при ошибке handler-а (по умолчанию ActionRetry).
  - `func (a *Consumer) WithPanicAction(action ErrorAction) *Consumer` — WithPanicAction — политика при panic в handler-е (по умолчанию ActionRetry).
  - `func (a *Consumer) WithSentryPayloadLimit(maxBytes int) *Consumer` — WithSentryPayloadLimit — отправлять в error-трекер первые maxBytes байт payload сообщения. По умолчанию payload не отправляется (в нём могут быть персональные данные); 0 и меньше - не отправлять.
- `type ErrorAction int` — ErrorAction определяет, что делать с сообщением при ошибке/панике.
  - constants: `ActionAck`, `ActionNack`, `ActionRetry`
- `type Publisher struct`
  - `func NewAmqpPublisher(conn *amqp.ConnectionWrapper, cfg ...config.Config) (*Publisher, error)`
  - `func (p *Publisher) Close() error`
  - `func (p *Publisher) Publish(topic string, payload any) error` — Publish - отправка одного сообщения (topic = routing key для direct/topic, см. config ниже)
  - `func (p *Publisher) PublishBatch(topic string, payloads []any) error`
  - `func (p *Publisher) PublishBatchCtx(ctx context.Context, topic string, payloads []any) error` — PublishBatchCtx - PublishBatch, ограниченный ctx (см. PublishCtx).
  - `func (p *Publisher) PublishBatchDelayed(topic string, payloads []any, delay time.Duration) error` — PublishBatchDelayed - PublishDelayed для набора сообщений.
  - `func (p *Publisher) PublishBatchDelayedCtx(ctx context.Context, topic string, payloads []any, delay time.Duration) error` — PublishBatchDelayedCtx - PublishBatchDelayed, ограниченный ctx.
  - `func (p *Publisher) PublishBatchDelayedWithMetaData(topic string, meta map[string]string, payloads []any, delay time.Duration) error` — PublishBatchDelayedWithMetaData - PublishDelayedWithMetaData для набора сообщений.
  - `func (p *Publisher) PublishBatchDelayedWithMetaDataCtx(ctx context.Context, topic string, meta map[string]string, payloads []any, delay time.Duration) error` — PublishBatchDelayedWithMetaDataCtx - PublishBatchDelayedWithMetaData, ограниченный ctx.
  - `func (p *Publisher) PublishBatchWithMetaData(topic string, meta map[string]string, payloads []any) error`
  - `func (p *Publisher) PublishBatchWithMetaDataCtx(ctx context.Context, topic string, meta map[string]string, payloads []any) error` — PublishBatchWithMetaDataCtx - PublishBatchWithMetaData, ограниченный ctx (см. PublishCtx).
  - `func (p *Publisher) PublishCtx(ctx context.Context, topic string, payload any) error` — PublishCtx - Publish, ограниченный ctx: отправка и ожидание подтверждения брокера (ConfirmDelivery). Id корреляции ctx (sdkctx.CorrelationID) уходит в метаданные correlation_id, если вызывающий не задал свой; так во всех…
  - `func (p *Publisher) PublishDelayed(topic string, payload any, delay time.Duration) error` — PublishDelayed - сообщение придёт в exchange публикатора с тем же routing key не раньше чем через delay.
  - `func (p *Publisher) PublishDelayedCtx(ctx context.Context, topic string, payload any, delay time.Duration) error` — PublishDelayedCtx - PublishDelayed, ограниченный ctx (объявление очереди и подтверждение брокера).
  - `func (p *Publisher) PublishDelayedWithMetaData(topic string, meta map[string]string, payload any, delay time.Duration) error` — PublishDelayedWithMetaData - PublishDelayed с метаданными (заголовками) сообщения.
  - `func (p *Publisher) PublishDelayedWithMetaDataCtx(ctx context.Context, topic string, meta map[string]string, payload any, delay time.Duration) error` — PublishDelayedWithMetaDataCtx - PublishDelayedWithMetaData, ограниченный ctx.
  - `func (p *Publisher) PublishWithMetaData(topic string, meta map[string]string, payload any) error`
  - `func (p *Publisher) PublishWithMetaDataCtx(ctx context.Context, topic string, meta map[string]string, payload any) error` — PublishWithMetaDataCtx - PublishWithMetaData, ограниченный ctx (см. PublishCtx).

