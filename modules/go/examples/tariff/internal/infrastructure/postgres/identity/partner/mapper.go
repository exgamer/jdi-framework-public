package partner

import (
	"example.com/parking-service/internal/common"
	partnerdomain "example.com/parking-service/internal/domains/identity/partner"
)

func rowToEntity(row *partnerRow) *partnerdomain.Partner {
	if row == nil {
		return nil
	}

	return &partnerdomain.Partner{
		ID:       row.ID,
		IsActive: row.IsActive,
		Currency: common.Currency(row.Currency),
	}
}
