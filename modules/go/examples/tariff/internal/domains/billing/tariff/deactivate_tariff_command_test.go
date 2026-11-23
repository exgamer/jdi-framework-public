package tariff

import (
	"context"
	"errors"
	"testing"
)

func TestDeactivateTariff_ClearsActiveAndDefault(t *testing.T) {
	repository := newFakeRepository(RestoreTariff(Tariff{ID: 1, PartnerID: 10}, TariffState{IsDefault: true, IsActive: true}))

	tariff, err := NewDeactivateTariffCommand(repository).Exec(context.Background(), 1, PartnerScope{IDs: []int64{10}})
	if err != nil {
		t.Fatal(err)
	}

	if tariff.IsActive() || repository.items[1].isActive || repository.items[1].isDefault {
		t.Fatalf("not deactivated: %+v", repository.items[1])
	}
}

func TestDeactivateTariffRejects(t *testing.T) {
	cases := map[string]struct {
		tariff *Tariff
		scope  PartnerScope
		want   error
	}{
		"foreign":        {activeTariff(1, 10), PartnerScope{IDs: []int64{20}}, ErrTariffNotFound},
		"already off":    {RestoreTariff(Tariff{ID: 1, PartnerID: 10}, TariffState{}), PartnerScope{All: true}, ErrTariffInactive},
		"missing tariff": {activeTariff(2, 10), PartnerScope{All: true}, ErrTariffNotFound},
	}

	for name, tc := range cases {
		repository := newFakeRepository(tc.tariff)

		_, err := NewDeactivateTariffCommand(repository).Exec(context.Background(), 1, tc.scope)
		if !errors.Is(err, tc.want) {
			t.Errorf("%s: got %v, want %v", name, err, tc.want)
		}

		if repository.writes != 0 {
			t.Errorf("%s: written", name)
		}
	}
}
