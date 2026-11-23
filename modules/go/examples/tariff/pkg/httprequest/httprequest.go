// Package httprequest Разбор id и пагинации из запроса: формат входа одинаков во всех обработчиках.
// Нарушение формата — сообщения по полям для 422
package httprequest

import (
	"net/http"
	"net/url"
	"strconv"
)

const (
	// MaxPage Глубже — дорогой OFFSET
	MaxPage = 10000
	// MaxPerPage Предел записей на странице
	MaxPerPage = 100
)

// Page Параметры страницы списка; Page ≥ 1 — смещение (Page-1)*PerPage считается без переполнения
type Page struct {
	Page    int
	PerPage int
}

// PathID Положительный id из сегмента пути; не число, ≤ 0 или больше bigint — false
func PathID(r *http.Request, name string) (int64, bool) {
	return parseID(r.PathValue(name))
}

// QueryID Необязательный положительный id из query: не передан — 0, true; не число или ≤ 0 — false
func QueryID(values url.Values, name string) (int64, bool) {
	if !values.Has(name) {
		return 0, true
	}

	return parseID(values.Get(name))
}

// Pagination page: не передан или 0 — 1, до MaxPage; per_page: не передан или 0 — defaultPerPage, до MaxPerPage.
// Вне границ — сообщения по полям
func Pagination(values url.Values, defaultPerPage int) (Page, map[string]string) {
	fields := map[string]string{}

	page, ok := parseBounded(values, "page", MaxPage)
	if !ok {
		fields["page"] = "page — целое от 0 до " + strconv.Itoa(MaxPage)
	}

	perPage, ok := parseBounded(values, "per_page", MaxPerPage)
	if !ok {
		fields["per_page"] = "per_page — целое от 0 до " + strconv.Itoa(MaxPerPage)
	}

	if perPage == 0 {
		perPage = defaultPerPage
	}

	return Page{Page: max(page, 1), PerPage: perPage}, fields
}

func parseID(raw string) (int64, bool) {
	id, err := strconv.ParseInt(raw, 10, 64)
	if err != nil || id <= 0 {
		return 0, false
	}

	return id, true
}

// parseBounded Не передан — 0; не число, отрицательное или больше upper — false
func parseBounded(values url.Values, name string, upper int) (int, bool) {
	if !values.Has(name) {
		return 0, true
	}

	value, err := strconv.Atoi(values.Get(name))
	if err != nil || value < 0 || value > upper {
		return 0, false
	}

	return value, true
}
