package tariff

import (
	"fmt"
	"net/url"
	"unicode/utf8"

	"example.com/parking-service/internal/common"
	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	"example.com/parking-service/pkg/httprequest"
)

// indexRequest Фильтр списка тарифов
type indexRequest struct {
	PartnerID int64
	Page      httprequest.Page
}

// createRequest Создание тарифа; 0 и пустая строка — поле не передано
type createRequest struct {
	PartnerID    int64  `json:"partner_id"`
	Name         string `json:"name"`
	Currency     string `json:"currency"`
	GraceMinutes int    `json:"grace_minutes"`
	Price        int64  `json:"price"`
}

// updateRequest Частичное обновление: nil — поле не передано и не меняется; состояние тарифа здесь не меняется
type updateRequest struct {
	Name         *string `json:"name"`
	GraceMinutes *int    `json:"grace_minutes"`
}

// parseIndexRequest Формат query; нарушение — сообщения по полям
func parseIndexRequest(values url.Values) (indexRequest, map[string]string) {
	page, fields := httprequest.Pagination(values, defaultPerPage)

	partnerID, ok := httprequest.QueryID(values, partnerIDField)
	if !ok {
		fields[partnerIDField] = "partner_id должен быть положительным целым числом"
	}

	return indexRequest{PartnerID: partnerID, Page: page}, fields
}

func (r createRequest) validate() map[string]string {
	fields := map[string]string{}

	if r.PartnerID <= 0 {
		fields[partnerIDField] = "partner_id обязателен и должен быть положительным целым числом"
	}

	if r.Name == "" || utf8.RuneCountInString(r.Name) > maxNameLength {
		fields[nameField] = fmt.Sprintf("название обязательно, до %d символов", maxNameLength)
	}

	if !common.Currency(r.Currency).IsValid() {
		fields["currency"] = "валюта — одна из KZT, RUB, USD"
	}

	if r.GraceMinutes < 0 || r.GraceMinutes > tariffdomain.MaxGraceMinutes {
		fields[graceMinutesField] = fmt.Sprintf(graceMinutesMessage, tariffdomain.MaxGraceMinutes)
	}

	if r.Price <= 0 || r.Price > maxPrice {
		fields["price"] = fmt.Sprintf("цена обязательна, от 1 до %d", maxPrice)
	}

	return fields
}

func (r updateRequest) validate() map[string]string {
	fields := map[string]string{}

	if r.Name != nil && utf8.RuneCountInString(*r.Name) > maxNameLength {
		fields[nameField] = fmt.Sprintf("название до %d символов", maxNameLength)
	}

	if r.GraceMinutes != nil && (*r.GraceMinutes < 0 || *r.GraceMinutes > tariffdomain.MaxGraceMinutes) {
		fields[graceMinutesField] = fmt.Sprintf(graceMinutesMessage, tariffdomain.MaxGraceMinutes)
	}

	return fields
}
