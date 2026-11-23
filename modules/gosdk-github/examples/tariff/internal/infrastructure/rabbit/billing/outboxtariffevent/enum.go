package outboxtariffevent

import "time"

// publishTimeout Предел ожидания подтверждения брокера: зависший брокер не держит запрос создания и прогон повтора
const publishTimeout = 5 * time.Second

const (
	// PublisherName Имя издателя событий тарифов в реестре SDK
	PublisherName = "billing-tariff-events"
	// exchangeName Topic exchange событий биллинга; routing key — RoutingKey события
	exchangeName = "billing"
)
