package common

// Currency Валюта расчётов (ISO 4217)
type Currency string

const (
	CurrencyKZT Currency = "KZT"
	CurrencyRUB Currency = "RUB"
	CurrencyUSD Currency = "USD"
)

// IsValid Валюта из поддерживаемых сервисом
func (c Currency) IsValid() bool {
	switch c {
	case CurrencyKZT, CurrencyRUB, CurrencyUSD:
		return true
	default:
		return false
	}
}
