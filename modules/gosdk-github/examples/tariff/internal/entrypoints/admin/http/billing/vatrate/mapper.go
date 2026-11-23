package vatrate

import (
	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
)

// createRequestToParams percent без значения — 0: binding required не пропускает такой запрос до маппера
func createRequestToParams(request createRequest) *vatratedomain.CreateParams {
	params := &vatratedomain.CreateParams{
		Name: request.Name,
	}

	if request.Percent != nil {
		params.Percent = *request.Percent
	}

	return params
}

func vatRateToData(vatRate *vatratedomain.VatRate) *vatRateData {
	if vatRate == nil {
		return nil
	}

	return &vatRateData{
		ID:        vatRate.ID,
		Name:      vatRate.Name,
		Percent:   vatRate.Percent,
		CreatedAt: vatRate.CreatedAt,
	}
}
