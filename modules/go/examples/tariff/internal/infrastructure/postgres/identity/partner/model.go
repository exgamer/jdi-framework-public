package partner

// partnerRow Строка identity.partners
type partnerRow struct {
	ID       int64
	IsActive bool
	// Currency char(3), ISO 4217
	Currency string
}
