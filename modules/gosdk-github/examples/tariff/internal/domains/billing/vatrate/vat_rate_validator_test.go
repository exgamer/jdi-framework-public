package vatrate_test

import (
	"testing"

	"github.com/stretchr/testify/assert"

	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
)

func TestValidateVatRate_ValidHasNoErrors(t *testing.T) {
	for _, percent := range []uint{0, 12, vatratedomain.MaxPercent} {
		fieldErrors := vatratedomain.ValidateVatRate(&vatratedomain.VatRate{Name: "НДС", Percent: percent})

		assert.Empty(t, fieldErrors, "percent %d", percent)
	}
}

func TestValidateVatRate_ErrorsByField(t *testing.T) {
	fieldErrors := vatratedomain.ValidateVatRate(&vatratedomain.VatRate{Name: "  ", Percent: vatratedomain.MaxPercent + 1})

	assert.Len(t, fieldErrors, 2)
	assert.Contains(t, fieldErrors, "name")
	assert.Contains(t, fieldErrors, "percent")
}
