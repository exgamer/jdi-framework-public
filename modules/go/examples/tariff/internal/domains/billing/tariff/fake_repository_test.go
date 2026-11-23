package tariff

import (
	"context"
	"maps"
	"slices"
)

// fakeRepository In-memory Repository: хранит копии, как строки БД; переходы — с тем же условием, что UPDATE в Postgres
type fakeRepository struct {
	items          map[int64]*Tariff
	nextID         int64
	writes         int
	makeDefaultErr error
}

func newFakeRepository(tariffs ...*Tariff) *fakeRepository {
	repository := &fakeRepository{items: map[int64]*Tariff{}}

	for _, tariff := range tariffs {
		stored := *tariff
		repository.items[tariff.ID] = &stored
		repository.nextID = max(repository.nextID, tariff.ID)
	}

	return repository
}

func (r *fakeRepository) GetByID(_ context.Context, id int64, scope PartnerScope) (*Tariff, error) {
	stored, ok := r.items[id]
	if !ok || !scope.Allows(stored.PartnerID) {
		return nil, nil
	}

	found := *stored

	return &found, nil
}

func (r *fakeRepository) GetDefaultByPartnerID(_ context.Context, partnerID int64) (*Tariff, error) {
	for _, stored := range r.items {
		if stored.PartnerID == partnerID && stored.isDefault {
			found := *stored

			return &found, nil
		}
	}

	return nil, nil
}

func (r *fakeRepository) Paginated(_ context.Context, search *Search) (*Paginated, error) {
	items := []*Tariff{}

	for _, id := range slices.Sorted(maps.Keys(r.items)) {
		stored := r.items[id]
		if search.Scope.Allows(stored.PartnerID) && (search.PartnerID == 0 || stored.PartnerID == search.PartnerID) {
			found := *stored
			items = append(items, &found)
		}
	}

	return &Paginated{Items: items, Total: int64(len(items))}, nil
}

func (r *fakeRepository) Create(_ context.Context, tariff *Tariff) (*Tariff, error) {
	r.writes++
	r.nextID++

	stored := *tariff
	stored.ID = r.nextID
	r.items[stored.ID] = &stored
	created := stored

	return &created, nil
}

func (r *fakeRepository) Update(_ context.Context, id int64, patch *Patch) (*Tariff, error) {
	r.writes++

	stored, ok := r.items[id]
	if !ok {
		return nil, nil
	}

	if patch.Name != nil {
		stored.Name = *patch.Name
	}

	if patch.GraceMinutes != nil {
		stored.GraceMinutes = *patch.GraceMinutes
	}

	updated := *stored

	return &updated, nil
}

func (r *fakeRepository) MakeDefault(_ context.Context, id int64) error {
	r.writes++

	if r.makeDefaultErr != nil {
		return r.makeDefaultErr
	}

	stored, ok := r.items[id]
	if !ok || !stored.isActive || stored.isDefault {
		return ErrTariffStateChanged
	}

	stored.isDefault = true

	return nil
}

func (r *fakeRepository) UnsetDefault(_ context.Context, id int64) error {
	r.writes++

	stored, ok := r.items[id]
	if !ok || !stored.isDefault {
		return ErrTariffStateChanged
	}

	stored.isDefault = false

	return nil
}

func (r *fakeRepository) Deactivate(_ context.Context, id int64) error {
	r.writes++

	stored, ok := r.items[id]
	if !ok || !stored.isActive {
		return ErrTariffStateChanged
	}

	stored.isActive = false
	stored.isDefault = false

	return nil
}

// fakeTxManager Вызывает fn с тем же репозиторием; при ошибке возвращает строки как до транзакции
type fakeTxManager struct {
	repository *fakeRepository
	calls      int
}

func (m *fakeTxManager) Exec(ctx context.Context, fn func(ctx context.Context, repository Repository) error) error {
	m.calls++

	snapshot := map[int64]*Tariff{}
	for id, stored := range m.repository.items {
		copied := *stored
		snapshot[id] = &copied
	}

	if err := fn(ctx, m.repository); err != nil {
		m.repository.items = snapshot

		return err
	}

	return nil
}

func activeTariff(id, partnerID int64) *Tariff {
	return RestoreTariff(Tariff{ID: id, PartnerID: partnerID, Name: "Стандарт", Currency: "KZT", Price: 100}, TariffState{IsActive: true})
}
