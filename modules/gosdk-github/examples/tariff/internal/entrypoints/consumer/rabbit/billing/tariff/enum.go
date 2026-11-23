package tariff

const (
	// ParkingDeactivatedQueue Своя очередь сервиса; NACK уходит в retry-очередь (DLX)
	ParkingDeactivatedQueue = "billing-tariff.parking-deactivated"
	// ParkingDeactivatedRetryQueue Без читателя: по TTL сообщение возвращается в ParkingDeactivatedQueue
	ParkingDeactivatedRetryQueue = "billing-tariff.parking-deactivated.retry"
)

// deathCountMetadataKey Сколько раз сообщение вернулось из retry-очереди; кладёт marshaler.DeathTolerantMarshaler SDK
const deathCountMetadataKey = "x-death-count"
