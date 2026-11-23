package vatrate

import "time"

// VatRate Ставка НДС — справочник без владельца
//
// Author: First Last <name@example.com>
type VatRate struct {
	ID   uint
	Name string
	// Percent Ставка в целых процентах: 12 — 12 %, 0 — нулевая ставка
	Percent   uint
	CreatedAt time.Time
}
