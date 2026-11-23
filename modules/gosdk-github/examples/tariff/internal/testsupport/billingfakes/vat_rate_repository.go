package billingfakes

import (
	"context"
	"time"

	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
)

// VatRateRepository In-memory vatratedomain.Repository для unit-тестов
type VatRateRepository struct {
	Items  map[uint]*vatratedomain.VatRate
	nextID uint
}

func NewVatRateRepository(items ...*vatratedomain.VatRate) *VatRateRepository {
	r := &VatRateRepository{Items: map[uint]*vatratedomain.VatRate{}}

	for _, item := range items {
		r.Items[item.ID] = item

		if item.ID > r.nextID {
			r.nextID = item.ID
		}
	}

	return r
}

func (r *VatRateRepository) GetByID(_ context.Context, id uint) (*vatratedomain.VatRate, error) {
	item, ok := r.Items[id]
	if !ok {
		return nil, nil
	}

	// Копия, как строка из БД: изменение у вызывающего не пишет в хранилище
	found := *item

	return &found, nil
}

// Create ID и время создания — как их ставит БД
func (r *VatRateRepository) Create(_ context.Context, vatRate *vatratedomain.VatRate) (*vatratedomain.VatRate, error) {
	r.nextID++
	created := *vatRate
	created.ID = r.nextID
	created.CreatedAt = time.Now()
	r.Items[created.ID] = &created

	return &created, nil
}
