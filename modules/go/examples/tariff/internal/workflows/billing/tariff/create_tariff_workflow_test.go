package tariff

import (
	"context"
	"errors"
	"slices"
	"testing"

	"example.com/parking-service/internal/common"
	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	partnerdomain "example.com/parking-service/internal/domains/identity/partner"
	"example.com/parking-service/pkg/apperror"
)

// steps Журнал шагов сценария: запись — после всех проверок
type steps []string

// fakeTariffRepository Пишет только Create; остальные методы workflow не вызывает — вызов упадёт на nil-интерфейсе
type fakeTariffRepository struct {
	tariffdomain.Repository
	steps   *steps
	created []*tariffdomain.Tariff
}

func (r *fakeTariffRepository) Create(_ context.Context, tariff *tariffdomain.Tariff) (*tariffdomain.Tariff, error) {
	*r.steps = append(*r.steps, "tariff:create")

	created := *tariff
	created.ID = int64(len(r.created) + 1)
	r.created = append(r.created, &created)

	return &created, nil
}

type fakePartnerRepository struct {
	partners map[int64]*partnerdomain.Partner
	steps    *steps
}

func (r *fakePartnerRepository) GetByID(_ context.Context, id int64) (*partnerdomain.Partner, error) {
	*r.steps = append(*r.steps, "partner:get")

	return r.partners[id], nil
}

type fakePriceLimitRepository struct {
	limit *tariffdomain.PriceLimit
	err   error
	steps *steps
}

func (r *fakePriceLimitRepository) GetByPartnerID(context.Context, int64) (*tariffdomain.PriceLimit, error) {
	*r.steps = append(*r.steps, "pricelimit:get")

	return r.limit, r.err
}

type fixture struct {
	steps       *steps
	tariffs     *fakeTariffRepository
	priceLimits *fakePriceLimitRepository
	workflow    *CreateTariffWorkflow
}

func newFixture(partner *partnerdomain.Partner) *fixture {
	log := &steps{}
	partners := &fakePartnerRepository{partners: map[int64]*partnerdomain.Partner{}, steps: log}
	tariffs := &fakeTariffRepository{steps: log}
	priceLimits := &fakePriceLimitRepository{steps: log}

	if partner != nil {
		partners.partners[partner.ID] = partner
	}

	return &fixture{
		steps:       log,
		tariffs:     tariffs,
		priceLimits: priceLimits,
		workflow:    NewCreateTariffWorkflow(tariffs, partners, priceLimits),
	}
}

func activePartner() *partnerdomain.Partner {
	return &partnerdomain.Partner{ID: 1, IsActive: true, Currency: common.CurrencyKZT}
}

func validParams() *CreateTariffParams {
	return &CreateTariffParams{PartnerID: 1, Name: "Стандарт", Currency: common.CurrencyKZT, Price: 500}
}

func assertFieldError(t *testing.T, err error, field string) {
	t.Helper()

	var validationErr *apperror.Error
	if !errors.As(err, &validationErr) || validationErr.Kind != apperror.KindValidation {
		t.Fatalf("got %v, want validation error", err)
	}

	if _, ok := validationErr.Fields[field]; !ok {
		t.Fatalf("fields %v, want %q", validationErr.Fields, field)
	}
}

// TestCreateTariff_WritesAfterAllChecks Запись — последней, после чтения партнёра и реестра; порядок чтений не проверяется
func TestCreateTariff_WritesAfterAllChecks(t *testing.T) {
	f := newFixture(activePartner())
	f.priceLimits.limit = &tariffdomain.PriceLimit{PartnerID: 1, MaxPrice: 500}

	tariff, err := f.workflow.Exec(context.Background(), validParams())
	if err != nil {
		t.Fatal(err)
	}

	if !tariff.IsActive() || tariff.IsDefault() || tariff.PartnerID != 1 {
		t.Fatalf("created: %+v", tariff)
	}

	reads, write := (*f.steps)[:len(*f.steps)-1], (*f.steps)[len(*f.steps)-1]
	slices.Sort(reads)

	if want := (steps{"partner:get", "pricelimit:get"}); write != "tariff:create" || !slices.Equal(reads, want) {
		t.Fatalf("steps %v, want reads %v, then tariff:create", *f.steps, want)
	}
}

func TestCreateTariff_InvariantsCheckedBeforeAnyRead(t *testing.T) {
	f := newFixture(activePartner())
	params := validParams()
	params.Name = " "

	_, err := f.workflow.Exec(context.Background(), params)

	assertFieldError(t, err, "name")

	if len(*f.steps) != 0 {
		t.Fatalf("storage touched: %v", *f.steps)
	}
}

func TestCreateTariff_PartnerRejected(t *testing.T) {
	cases := map[string]*partnerdomain.Partner{
		"not found": nil,
		"inactive":  {ID: 1, IsActive: false, Currency: common.CurrencyKZT},
	}

	for name, partner := range cases {
		f := newFixture(partner)

		_, err := f.workflow.Exec(context.Background(), validParams())

		assertFieldError(t, err, "partner_id")

		if len(f.tariffs.created) != 0 {
			t.Errorf("%s: tariff written", name)
		}
	}
}

func TestCreateTariff_CurrencyOtherThanPartners(t *testing.T) {
	f := newFixture(activePartner())
	params := validParams()
	params.Currency = common.CurrencyUSD

	_, err := f.workflow.Exec(context.Background(), params)

	assertFieldError(t, err, "currency")

	if len(f.tariffs.created) != 0 {
		t.Fatal("tariff written")
	}
}

func TestCreateTariff_PriceAboveLimit(t *testing.T) {
	f := newFixture(activePartner())
	f.priceLimits.limit = &tariffdomain.PriceLimit{PartnerID: 1, MaxPrice: 499}

	_, err := f.workflow.Exec(context.Background(), validParams())

	assertFieldError(t, err, "price")

	if len(f.tariffs.created) != 0 {
		t.Fatal("tariff written")
	}
}

func TestCreateTariff_RegistryFailureStopsWithoutWrite(t *testing.T) {
	f := newFixture(activePartner())
	f.priceLimits.err = errors.New("registry unavailable")

	_, err := f.workflow.Exec(context.Background(), validParams())
	if !errors.Is(err, f.priceLimits.err) {
		t.Fatalf("got %v, want registry error", err)
	}

	if len(f.tariffs.created) != 0 {
		t.Fatal("tariff written")
	}
}
