package middleware

import "time"

// SignatureSettings Подпись машинного вызова партнёра из конфига
type SignatureSettings struct {
	// Secret Общий HMAC-секрет
	Secret string
	// Tolerance Допустимый разбег часов отправителя и сервиса
	Tolerance time.Duration
	// Now Часы для окна подписи: time.Now в сборке, фиксированное время в тесте
	Now func() time.Time
}
