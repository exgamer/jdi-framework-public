package admin

import "strconv"

// key Ключ кеша администратора по ID
func key(adminID uint) string {
	return keyPrefix + strconv.FormatUint(uint64(adminID), 10)
}
