package vatrate

import (
	vatratehttp "example.com/parking-service/internal/entrypoints/admin/http/billing/vatrate"
)

func newHandlersFactory(servicesFactory *servicesFactory) *handlersFactory {
	return &handlersFactory{
		VatRateHandler: vatratehttp.NewHandler(servicesFactory.VatRateService),
	}
}

type handlersFactory struct {
	VatRateHandler *vatratehttp.Handler
}
