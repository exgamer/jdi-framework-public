package tariff

// tariffRow Строка billing.tariffs
type tariffRow struct {
	ID        int64
	PartnerID int64
	Name      string
	// Currency char(3), ISO 4217
	Currency     string
	GraceMinutes int
	Price        int64
	IsDefault    bool
	IsActive     bool
}
