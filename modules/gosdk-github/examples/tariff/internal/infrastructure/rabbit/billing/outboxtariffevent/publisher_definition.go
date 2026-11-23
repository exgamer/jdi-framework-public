package outboxtariffevent

import (
	"github.com/exgamer/gosdk-rabbit-core/pkg/config"
)

// NewPublisherDefinition Издатель событий тарифов: durable topic exchange, persistent-сообщения, подтверждение брокера
func NewPublisherDefinition() config.PublisherDefinition {
	return config.NewPublisherDefinition(PublisherName, config.NewPublisherTopicDurableConfig(exchangeName)...)
}
