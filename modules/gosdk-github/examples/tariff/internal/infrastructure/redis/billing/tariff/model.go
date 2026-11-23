package tariff

import "example.com/parking-service/internal/common"

// tariff Тариф в кеше; формат значения изменился (новое поле, другой тип) — новая версия ключа в keyPrefix:
// запись старого формата без поля прочиталась бы нулевым значением до конца TTL
type tariff struct {
	ID           uint
	ParkingID    uint
	Name         string
	Currency     common.Currency
	IsDefault    bool
	IsActive     bool
	GraceMinutes uint
	Price        uint
}
