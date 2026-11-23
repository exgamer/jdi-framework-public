package tariff

import (
	"context"
	"errors"
	"testing"
)

func newSetDefaultCommand(repository *fakeRepository) (*SetDefaultTariffCommand, *fakeTxManager) {
	txManager := &fakeTxManager{repository: repository}

	return NewSetDefaultTariffCommand(repository, txManager), txManager
}

func TestSetDefaultMovesFlagInOneTransaction(t *testing.T) {
	previous := RestoreTariff(Tariff{ID: 1, PartnerID: 10}, TariffState{IsDefault: true, IsActive: true})
	repository := newFakeRepository(previous, activeTariff(2, 10))
	command, txManager := newSetDefaultCommand(repository)

	tariff, err := command.Exec(context.Background(), 2, PartnerScope{IDs: []int64{10}})
	if err != nil {
		t.Fatal(err)
	}

	if !tariff.IsDefault() || !repository.items[2].isDefault || repository.items[1].isDefault {
		t.Fatalf("flag not moved: new=%v previous=%v", repository.items[2].isDefault, repository.items[1].isDefault)
	}

	if txManager.calls != 1 {
		t.Fatalf("transactions: %d, want 1", txManager.calls)
	}
}

func TestSetDefaultAlreadyDefaultWritesNothing(t *testing.T) {
	repository := newFakeRepository(RestoreTariff(Tariff{ID: 1, PartnerID: 10}, TariffState{IsDefault: true, IsActive: true}))
	command, txManager := newSetDefaultCommand(repository)

	if _, err := command.Exec(context.Background(), 1, PartnerScope{All: true}); err != nil {
		t.Fatal(err)
	}

	if txManager.calls != 0 || repository.writes != 0 {
		t.Fatalf("repeat wrote: tx=%d writes=%d", txManager.calls, repository.writes)
	}
}

func TestSetDefaultRejects(t *testing.T) {
	cases := map[string]struct {
		tariff *Tariff
		scope  PartnerScope
		want   error
	}{
		"foreign":    {activeTariff(1, 10), PartnerScope{IDs: []int64{20}}, ErrTariffNotFound},
		"zero scope": {activeTariff(1, 10), PartnerScope{}, ErrTariffNotFound},
		"inactive":   {RestoreTariff(Tariff{ID: 1, PartnerID: 10}, TariffState{}), PartnerScope{All: true}, ErrTariffInactive},
	}

	for name, tc := range cases {
		repository := newFakeRepository(tc.tariff)
		command, txManager := newSetDefaultCommand(repository)

		_, err := command.Exec(context.Background(), 1, tc.scope)
		if !errors.Is(err, tc.want) {
			t.Errorf("%s: got %v, want %v", name, err, tc.want)
		}

		if txManager.calls != 0 {
			t.Errorf("%s: transaction opened", name)
		}
	}
}

// TestSetDefaultUniqueIndexRollsBack Параллельная смена заняла флаг: ошибка индекса, снятие флага с прежнего откатывается
func TestSetDefaultUniqueIndexRollsBack(t *testing.T) {
	previous := RestoreTariff(Tariff{ID: 1, PartnerID: 10}, TariffState{IsDefault: true, IsActive: true})
	repository := newFakeRepository(previous, activeTariff(2, 10))
	repository.makeDefaultErr = ErrDefaultTariffTaken
	command, _ := newSetDefaultCommand(repository)

	_, err := command.Exec(context.Background(), 2, PartnerScope{All: true})
	if !errors.Is(err, ErrDefaultTariffTaken) {
		t.Fatalf("got %v, want ErrDefaultTariffTaken", err)
	}

	if !repository.items[1].isDefault {
		t.Fatal("previous default lost after rollback")
	}
}
