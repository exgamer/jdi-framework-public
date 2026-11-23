package vatrate_test

import (
	"context"
	"testing"

	"github.com/exgamer/gosdk-core/pkg/exception"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
	"example.com/parking-service/internal/testsupport/billingfakes"
)

// requireAppException Ошибка — AppException вида kind; возвращает её поля для проверки
func requireAppException(t *testing.T, err error, kind exception.ErrorKind) map[string]any {
	t.Helper()

	var appException *exception.AppException
	require.ErrorAs(t, err, &appException)
	assert.Equal(t, kind, appException.Kind)

	return appException.Context
}

func TestService_GetByID_Found(t *testing.T) {
	vatRates := billingfakes.NewVatRateRepository(&vatratedomain.VatRate{ID: 1, Name: "НДС", Percent: 12})
	service := vatratedomain.NewService(vatRates)

	vatRate, err := service.GetByID(context.Background(), 1)

	require.NoError(t, err)
	assert.Equal(t, uint(12), vatRate.Percent)
}

func TestService_GetByID_MissingIsNotFound(t *testing.T) {
	service := vatratedomain.NewService(billingfakes.NewVatRateRepository())

	_, err := service.GetByID(context.Background(), 1)

	requireAppException(t, err, exception.ErrorKindNotFound)
}

func TestService_Create_Saves(t *testing.T) {
	vatRates := billingfakes.NewVatRateRepository()
	service := vatratedomain.NewService(vatRates)

	created, err := service.Create(context.Background(), &vatratedomain.CreateParams{Name: "Нулевая", Percent: 0})

	require.NoError(t, err)
	assert.NotZero(t, created.ID)
	assert.Equal(t, "Нулевая", vatRates.Items[created.ID].Name)
}

func TestService_Create_InvalidIs422(t *testing.T) {
	vatRates := billingfakes.NewVatRateRepository()
	service := vatratedomain.NewService(vatRates)

	_, err := service.Create(context.Background(), &vatratedomain.CreateParams{Name: " ", Percent: vatratedomain.MaxPercent + 1})

	fieldErrors := requireAppException(t, err, exception.ErrorKindValidation)
	assert.Contains(t, fieldErrors, "name")
	assert.Contains(t, fieldErrors, "percent")
	assert.Empty(t, vatRates.Items, "ставка не сохранена")
}
