package tariff

import (
	amqpdriver "github.com/ThreeDotsLabs/watermill-amqp/v2/pkg/amqp"
	"github.com/exgamer/gosdk-rabbit-core/pkg/config"
	"github.com/exgamer/gosdk-rabbit-core/pkg/enums"
	amqp "github.com/rabbitmq/amqp091-go"
)

// GetConsumers Подписки модуля тарифов: очередь с DLX-аргументами и NoRequeueOnNack;
// своя политика DLX — SDK (rabbit-core ≥ v1.2.0) не ставит свои повторы и .dlq; маршалер DeathTolerantMarshaler (x-death → metadata)
// ставит NewConsumerByConfigs
func GetConsumers(consumer *Consumer) []config.HandlerRegister {
	parkingDeactivatedConfig := config.NewConsumerByConfigs(
		amqpdriver.QueueBindConfig{
			GenerateRoutingKey: func(string) string { return "handbook.parking.deactivated" },
		},
		amqpdriver.ConsumeConfig{
			Consumer:        "billing-tariff-parking-deactivated",
			Qos:             amqpdriver.QosConfig{PrefetchCount: 10},
			NoRequeueOnNack: true,
		},
		amqpdriver.ExchangeConfig{
			GenerateName: func(string) string { return "handbook" },
			Type:         enums.TopicExchange,
			Durable:      true,
		},
		amqpdriver.QueueConfig{
			GenerateName: func(string) string { return ParkingDeactivatedQueue },
			Durable:      true,
			Arguments: amqp.Table{
				"x-dead-letter-exchange":    "",
				"x-dead-letter-routing-key": ParkingDeactivatedRetryQueue,
			},
		},
	)

	return []config.HandlerRegister{
		{
			Handler: consumer.Consume,
			Config:  parkingDeactivatedConfig,
		},
	}
}
