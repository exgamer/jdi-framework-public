package vatrate

import (
	"github.com/exgamer/gosdk-http-core/pkg/gin/validation"
)

// createRequest Создание ставки НДС
type createRequest struct {
	validation.Request
	Name string `json:"name" binding:"required,max=255"`
	// Percent Указатель: 0 — нулевая ставка, а не пропущенное поле
	Percent *uint `json:"percent" binding:"required,lte=100"`
}
