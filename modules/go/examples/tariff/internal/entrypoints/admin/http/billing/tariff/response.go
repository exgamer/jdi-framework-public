package tariff

// tariffData Тариф в ответе
type tariffData struct {
	ID           int64  `json:"id"`
	PartnerID    int64  `json:"partner_id"`
	Name         string `json:"name"`
	Currency     string `json:"currency"`
	GraceMinutes int    `json:"grace_minutes"`
	Price        int64  `json:"price"`
	IsDefault    bool   `json:"is_default"`
	IsActive     bool   `json:"is_active"`
}

// tariffResponse Только для документации API: обёртку собирает httpresponse.Writer
type tariffResponse struct {
	Data tariffData `json:"data"`
}

// tariffListResponse Только для документации API
type tariffListResponse struct {
	Data []tariffData `json:"data"`
	Meta struct {
		Page    int   `json:"page"`
		PerPage int   `json:"per_page"`
		Total   int64 `json:"total"`
	} `json:"meta"`
}

// errorResponse Только для документации API; fields — только у 422
type errorResponse struct {
	Error struct {
		Code    string            `json:"code"`
		Message string            `json:"message"`
		Fields  map[string]string `json:"fields,omitempty"`
	} `json:"error"`
}
