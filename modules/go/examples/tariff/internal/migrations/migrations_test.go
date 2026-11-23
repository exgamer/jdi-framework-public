package migrations

import (
	"slices"
	"testing"
)

func TestLoadPairsUpAndDownInOrder(t *testing.T) {
	all, err := load()
	if err != nil {
		t.Fatal(err)
	}

	if len(all) == 0 {
		t.Fatal("no migrations embedded")
	}

	versions := make([]string, 0, len(all))

	for _, m := range all {
		if m.Up == "" || m.Down == "" {
			t.Errorf("%s: empty up or down", m.Version)
		}

		versions = append(versions, m.Version)
	}

	if !slices.IsSorted(versions) {
		t.Fatalf("versions not sorted: %v", versions)
	}
}
