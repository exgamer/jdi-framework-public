package tariff

import (
	"context"
	"errors"
	"testing"

	"example.com/parking-service/pkg/apperror"
)

func TestServiceGetByIDScope(t *testing.T) {
	service := NewService(newFakeRepository(activeTariff(1, 10)))

	cases := map[string]struct {
		scope PartnerScope
		want  error
	}{
		"own partner":     {PartnerScope{IDs: []int64{10}}, nil},
		"all":             {PartnerScope{All: true}, nil},
		"foreign partner": {PartnerScope{IDs: []int64{20}}, ErrTariffNotFound},
		"zero scope":      {PartnerScope{}, ErrTariffNotFound},
	}

	for name, tc := range cases {
		_, err := service.GetByID(context.Background(), 1, tc.scope)
		if !errors.Is(err, tc.want) {
			t.Errorf("%s: got %v, want %v", name, err, tc.want)
		}
	}
}

func TestServiceUpdate_ChangesOnlyPassedFields(t *testing.T) {
	repository := newFakeRepository(activeTariff(1, 10))
	service := NewService(repository)
	name := "Ночной"

	updated, err := service.Update(context.Background(), 1, PartnerScope{IDs: []int64{10}}, &Patch{Name: &name})
	if err != nil {
		t.Fatal(err)
	}

	if updated.Name != name || updated.Price != 100 {
		t.Fatalf("updated: %+v", updated)
	}
}

func TestServiceUpdateForeignTariffIsNotFoundWithoutWrite(t *testing.T) {
	repository := newFakeRepository(activeTariff(1, 10))
	name := "Ночной"

	_, err := NewService(repository).Update(context.Background(), 1, PartnerScope{IDs: []int64{20}}, &Patch{Name: &name})
	if !errors.Is(err, ErrTariffNotFound) {
		t.Fatalf("got %v, want ErrTariffNotFound", err)
	}

	if repository.writes != 0 {
		t.Fatalf("foreign tariff written %d times", repository.writes)
	}
}

func TestServiceUpdateInvalidPatchWithoutWrite(t *testing.T) {
	repository := newFakeRepository(activeTariff(1, 10))
	blank := ""

	_, err := NewService(repository).Update(context.Background(), 1, PartnerScope{All: true}, &Patch{Name: &blank})

	var validationErr *apperror.Error
	if !errors.As(err, &validationErr) || validationErr.Kind != apperror.KindValidation {
		t.Fatalf("got %v, want validation error", err)
	}

	if repository.writes != 0 {
		t.Fatal("invalid patch written")
	}
}
