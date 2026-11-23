package tariff

import (
	"errors"
	"testing"
)

func TestNewTariffIsActiveAndNotDefault(t *testing.T) {
	tariff := NewTariff(Tariff{Name: "Стандарт"})

	if !tariff.IsActive() || tariff.IsDefault() {
		t.Fatalf("new tariff: active=%v default=%v", tariff.IsActive(), tariff.IsDefault())
	}
}

func TestMakeDefaultRejectsInactive(t *testing.T) {
	tariff := RestoreTariff(Tariff{ID: 1}, TariffState{})

	if err := tariff.CanMakeDefault(); !errors.Is(err, ErrTariffInactive) {
		t.Fatalf("allowance: got %v, want ErrTariffInactive", err)
	}

	if err := tariff.MakeDefault(); !errors.Is(err, ErrTariffInactive) {
		t.Fatalf("got %v, want ErrTariffInactive", err)
	}

	if tariff.IsDefault() {
		t.Fatal("state changed on rejected transition")
	}
}

func TestDeactivateClearsDefault(t *testing.T) {
	tariff := RestoreTariff(Tariff{ID: 1}, TariffState{IsDefault: true, IsActive: true})

	if err := tariff.Deactivate(); err != nil {
		t.Fatal(err)
	}

	if tariff.IsActive() || tariff.IsDefault() {
		t.Fatalf("deactivated: active=%v default=%v", tariff.IsActive(), tariff.IsDefault())
	}

	if err := tariff.Deactivate(); !errors.Is(err, ErrTariffInactive) {
		t.Fatalf("second deactivate: got %v, want ErrTariffInactive", err)
	}
}

func TestPartnerScope(t *testing.T) {
	cases := map[string]struct {
		scope PartnerScope
		want  bool
	}{
		"all":         {PartnerScope{All: true}, true},
		"own":         {PartnerScope{IDs: []int64{1, 2}}, true},
		"foreign":     {PartnerScope{IDs: []int64{2}}, false},
		"zero value":  {PartnerScope{}, false},
		"empty slice": {PartnerScope{IDs: []int64{}}, false},
	}

	for name, tc := range cases {
		if got := tc.scope.Allows(1); got != tc.want {
			t.Errorf("%s: Allows(1) = %v, want %v", name, got, tc.want)
		}
	}
}
