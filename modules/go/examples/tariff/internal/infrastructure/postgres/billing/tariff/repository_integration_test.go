//go:build integration

package tariff

import (
	"context"
	"errors"
	"testing"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	"example.com/parking-service/internal/testsupport/postgrestest"
)

func newTariff(partnerID int64, name string) *tariffdomain.Tariff {
	return tariffdomain.NewTariff(tariffdomain.Tariff{PartnerID: partnerID, Name: name, Currency: "KZT", Price: 100})
}

func TestRepository_ScopeAndPagination(t *testing.T) {
	db := postgrestest.Open(t)
	postgrestest.Exec(t, db, `INSERT INTO identity.partners (id, currency) VALUES (1, 'KZT'), (2, 'KZT')`)
	repository := NewRepository(db)
	ctx := t.Context()

	own, err := repository.Create(ctx, newTariff(1, "Свой"))
	if err != nil {
		t.Fatal(err)
	}

	if _, err := repository.Create(ctx, newTariff(2, "Чужой")); err != nil {
		t.Fatal(err)
	}

	if !own.IsActive() || own.IsDefault() || own.ID == 0 {
		t.Fatalf("created %+v", own)
	}

	cases := map[string]struct {
		scope tariffdomain.PartnerScope
		found bool
	}{
		"own":        {tariffdomain.PartnerScope{IDs: []int64{1}}, true},
		"all":        {tariffdomain.PartnerScope{All: true}, true},
		"foreign":    {tariffdomain.PartnerScope{IDs: []int64{2}}, false},
		"zero scope": {tariffdomain.PartnerScope{}, false},
	}

	for name, tc := range cases {
		got, err := repository.GetByID(ctx, own.ID, tc.scope)
		if err != nil || (got != nil) != tc.found {
			t.Errorf("%s: got %+v, err %v", name, got, err)
		}
	}

	page, err := repository.Paginated(ctx, &tariffdomain.Search{Scope: tariffdomain.PartnerScope{All: true}, Page: 1, PerPage: 1})
	if err != nil || page.Total != 2 || len(page.Items) != 1 || page.Items[0].Name != "Чужой" {
		t.Fatalf("all, newest first: %+v, %v", page, err)
	}

	scoped, err := repository.Paginated(ctx, &tariffdomain.Search{Scope: tariffdomain.PartnerScope{IDs: []int64{1}}, Page: 1, PerPage: 20})
	if err != nil || scoped.Total != 1 || scoped.Items[0].ID != own.ID {
		t.Fatalf("scoped: %+v, %v", scoped, err)
	}

	filtered, err := repository.Paginated(ctx, &tariffdomain.Search{PartnerID: 2, Scope: tariffdomain.PartnerScope{IDs: []int64{1}}, Page: 1, PerPage: 20})
	if err != nil || filtered.Total != 0 || len(filtered.Items) != 0 {
		t.Fatalf("filter outside scope: %+v, %v", filtered, err)
	}
}

func TestRepository_UpdateKeepsMissingFields(t *testing.T) {
	db := postgrestest.Open(t)
	postgrestest.Exec(t, db, `INSERT INTO identity.partners (id, currency) VALUES (1, 'KZT')`)
	repository := NewRepository(db)

	created, err := repository.Create(t.Context(), newTariff(1, "Старый"))
	if err != nil {
		t.Fatal(err)
	}

	grace := 15

	updated, err := repository.Update(t.Context(), created.ID, &tariffdomain.Patch{GraceMinutes: &grace})
	if err != nil || updated.Name != "Старый" || updated.GraceMinutes != 15 {
		t.Fatalf("updated %+v, %v", updated, err)
	}

	missing, err := repository.Update(t.Context(), created.ID+100, &tariffdomain.Patch{GraceMinutes: &grace})
	if err != nil || missing != nil {
		t.Fatalf("missing: %+v, %v", missing, err)
	}
}

// TestRepository_DefaultTransitions Уникальный индекс — ErrDefaultTariffTaken, повтор перехода — ErrTariffStateChanged,
// ошибка в транзакции откатывает снятие флага
func TestRepository_DefaultTransitions(t *testing.T) {
	db := postgrestest.Open(t)
	postgrestest.Exec(t, db, `INSERT INTO identity.partners (id, currency) VALUES (1, 'KZT')`)
	repository := NewRepository(db)
	ctx := t.Context()

	first, err := repository.Create(ctx, newTariff(1, "Первый"))
	if err != nil {
		t.Fatal(err)
	}

	second, err := repository.Create(ctx, newTariff(1, "Второй"))
	if err != nil {
		t.Fatal(err)
	}

	if err := repository.MakeDefault(ctx, first.ID); err != nil {
		t.Fatal(err)
	}

	if err := repository.MakeDefault(ctx, first.ID); !errors.Is(err, tariffdomain.ErrTariffStateChanged) {
		t.Fatalf("repeat: got %v", err)
	}

	if err := repository.MakeDefault(ctx, second.ID); !errors.Is(err, tariffdomain.ErrDefaultTariffTaken) {
		t.Fatalf("second default: got %v", err)
	}

	err = NewTxManager(db).Exec(ctx, func(ctx context.Context, txRepository tariffdomain.Repository) error {
		if err := txRepository.UnsetDefault(ctx, first.ID); err != nil {
			return err
		}

		return errors.New("abort")
	})
	if err == nil {
		t.Fatal("transaction error lost")
	}

	current, err := repository.GetDefaultByPartnerID(ctx, 1)
	if err != nil || current == nil || current.ID != first.ID {
		t.Fatalf("rollback lost default: %+v, %v", current, err)
	}

	if err := repository.Deactivate(ctx, first.ID); err != nil {
		t.Fatal(err)
	}

	if err := repository.Deactivate(ctx, first.ID); !errors.Is(err, tariffdomain.ErrTariffStateChanged) {
		t.Fatalf("repeat deactivate: got %v", err)
	}

	if current, err := repository.GetDefaultByPartnerID(ctx, 1); err != nil || current != nil {
		t.Fatalf("deactivated stays default: %+v, %v", current, err)
	}
}
