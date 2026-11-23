package tariff

import (
	"errors"
	"maps"
	"slices"
	"testing"

	"example.com/parking-service/pkg/apperror"
)

func TestValidateTariff_ReportsEveryBrokenField(t *testing.T) {
	cases := map[string]struct {
		tariff Tariff
		fields []string
	}{
		"valid":          {Tariff{Name: "Стандарт", Currency: "KZT", Price: 1, GraceMinutes: MaxGraceMinutes}, nil},
		"blank name":     {Tariff{Name: "  ", Currency: "KZT", Price: 1}, []string{"name"}},
		"unknown":        {Tariff{Name: "Стандарт", Currency: "EUR", Price: 1}, []string{"currency"}},
		"zero price":     {Tariff{Name: "Стандарт", Currency: "KZT"}, []string{"price"}},
		"grace too long": {Tariff{Name: "Стандарт", Currency: "KZT", Price: 1, GraceMinutes: MaxGraceMinutes + 1}, []string{"grace_minutes"}},
		"all at once":    {Tariff{GraceMinutes: -1}, []string{"currency", "grace_minutes", "name", "price"}},
	}

	for name, tc := range cases {
		err := ValidateTariff(NewTariff(tc.tariff))
		if got := validationFields(t, err); !slices.Equal(got, tc.fields) {
			t.Errorf("%s: fields %v, want %v", name, got, tc.fields)
		}
	}
}

func TestValidatePatchChecksOnlyPassedFields(t *testing.T) {
	if err := ValidatePatch(&Patch{}); err != nil {
		t.Fatalf("empty patch: %v", err)
	}

	blank := " "
	tooLong := MaxGraceMinutes + 1

	err := ValidatePatch(&Patch{Name: &blank, GraceMinutes: &tooLong})
	if got := validationFields(t, err); !slices.Equal(got, []string{"grace_minutes", "name"}) {
		t.Fatalf("fields %v", got)
	}
}

func validationFields(t *testing.T, err error) []string {
	t.Helper()

	if err == nil {
		return nil
	}

	var validationErr *apperror.Error
	if !errors.As(err, &validationErr) || validationErr.Kind != apperror.KindValidation {
		t.Fatalf("got %v, want validation error", err)
	}

	return slices.Sorted(maps.Keys(validationErr.Fields))
}
