package pricelimits

// priceLimitResponse Ответ реестра: {"data": {...}}
type priceLimitResponse struct {
	Data priceLimit `json:"data"`
}

// priceLimit Лимит цены партнёра в ответе реестра
type priceLimit struct {
	PartnerID int64 `json:"partner_id"`
	MaxPrice  int64 `json:"max_price"`
}
