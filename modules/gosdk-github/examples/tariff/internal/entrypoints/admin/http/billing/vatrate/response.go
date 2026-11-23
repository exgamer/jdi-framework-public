package vatrate

import (
	"time"

	"github.com/exgamer/gosdk-http-core/pkg/structures"
)

// vatRateData Ставка НДС в ответе
type vatRateData struct {
	ID        uint      `json:"id"`
	Name      string    `json:"name"`
	Percent   uint      `json:"percent"`
	CreatedAt time.Time `json:"created_at"`
}

type vatRateResponse struct {
	structures.Response[vatRateData]
}
