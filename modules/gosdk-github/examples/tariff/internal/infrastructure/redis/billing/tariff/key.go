package tariff

import "strconv"

// key Ключ кеша тарифа по ID
func key(id uint) string {
	return keyPrefix + strconv.FormatUint(uint64(id), 10)
}
