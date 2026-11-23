package tariff

import (
	"example.com/parking-service/internal/common"
	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	tariffworkflow "example.com/parking-service/internal/workflows/billing/tariff"
	"example.com/parking-service/pkg/httpresponse"
)

func indexRequestToSearch(request indexRequest, scope tariffdomain.PartnerScope) *tariffdomain.Search {
	return &tariffdomain.Search{
		PartnerID: request.PartnerID,
		Scope:     scope,
		Page:      request.Page.Page,
		PerPage:   request.Page.PerPage,
	}
}

func createRequestToParams(request createRequest) *tariffworkflow.CreateTariffParams {
	return &tariffworkflow.CreateTariffParams{
		PartnerID:    request.PartnerID,
		Name:         request.Name,
		Currency:     common.Currency(request.Currency),
		GraceMinutes: request.GraceMinutes,
		Price:        request.Price,
	}
}

func updateRequestToPatch(request updateRequest) *tariffdomain.Patch {
	return &tariffdomain.Patch{
		Name:         request.Name,
		GraceMinutes: request.GraceMinutes,
	}
}

func tariffToData(tariff *tariffdomain.Tariff) *tariffData {
	if tariff == nil {
		return nil
	}

	return &tariffData{
		ID:           tariff.ID,
		PartnerID:    tariff.PartnerID,
		Name:         tariff.Name,
		Currency:     string(tariff.Currency),
		GraceMinutes: tariff.GraceMinutes,
		Price:        tariff.Price,
		IsDefault:    tariff.IsDefault(),
		IsActive:     tariff.IsActive(),
	}
}

func paginatedToData(paginated *tariffdomain.Paginated) []*tariffData {
	if paginated == nil {
		return []*tariffData{}
	}

	items := make([]*tariffData, 0, len(paginated.Items))

	for _, tariff := range paginated.Items {
		items = append(items, tariffToData(tariff))
	}

	return items
}

func listMeta(request indexRequest, paginated *tariffdomain.Paginated) httpresponse.ListMeta {
	meta := httpresponse.ListMeta{Page: request.Page.Page, PerPage: request.Page.PerPage}
	if paginated != nil {
		meta.Total = paginated.Total
	}

	return meta
}
