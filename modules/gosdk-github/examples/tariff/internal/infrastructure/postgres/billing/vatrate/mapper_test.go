package vatrate

import (
	"testing"
	"time"

	"github.com/stretchr/testify/assert"

	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
)

func TestVatRateMapper_RoundTrip(t *testing.T) {
	entity := &vatratedomain.VatRate{ID: 3, Name: "НДС", Percent: 12, CreatedAt: time.Date(2026, 11, 17, 10, 0, 0, 0, time.UTC)}

	assert.Equal(t, entity, modelToEntity(entityToModel(entity)))
}

func TestVatRateMapper_NilIsNil(t *testing.T) {
	assert.Nil(t, modelToEntity(nil))
	assert.Nil(t, entityToModel(nil))
}
