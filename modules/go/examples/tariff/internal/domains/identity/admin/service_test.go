package admin

import (
	"context"
	"errors"
	"testing"
	"time"
)

const testGuardName = "admin-api"

type fakeVerifier struct {
	claims *TokenClaims
	err    error
}

func (f fakeVerifier) Verify(string) (*TokenClaims, error) {
	return f.claims, f.err
}

type fakeRepository struct {
	admin       *Admin
	permissions []string
	partnerIDs  []int64
	err         error
}

func (f *fakeRepository) GetByID(context.Context, int64) (*Admin, error) {
	return f.admin, f.err
}

func (f *fakeRepository) GetPermissionNames(context.Context, int64) ([]string, error) {
	return f.permissions, nil
}

func (f *fakeRepository) GetAllowedPartnerIDs(context.Context, int64) ([]int64, error) {
	return f.partnerIDs, nil
}

func validClaims(adminID int64) fakeVerifier {
	return fakeVerifier{claims: &TokenClaims{AdminID: adminID, GuardName: testGuardName}}
}

func newService(verifier TokenVerifier, repository Repository) *Service {
	return NewService(verifier, repository, AuthSettings{GuardName: testGuardName})
}

func TestAuthenticateLoadsPermissionsAndPartners(t *testing.T) {
	repository := &fakeRepository{
		admin:       &Admin{ID: 7},
		permissions: []string{"parking.admin.tariffs.view"},
		partnerIDs:  []int64{3},
	}

	admin, err := newService(validClaims(7), repository).Authenticate(context.Background(), "token")
	if err != nil {
		t.Fatal(err)
	}

	if !admin.HasPermission("parking.admin.tariffs.view") || len(admin.AllowedPartnerIDs) != 1 {
		t.Fatalf("permissions or partners not loaded: %+v", admin)
	}
}

func TestAuthenticateRejects(t *testing.T) {
	revokedAt := time.Now()
	storageErr := errors.New("db down")

	cases := map[string]struct {
		verifier   fakeVerifier
		repository *fakeRepository
		want       error
	}{
		"bad signature": {fakeVerifier{err: errors.New("boom")}, &fakeRepository{}, ErrInvalidToken},
		"other guard":   {fakeVerifier{claims: &TokenClaims{AdminID: 1, GuardName: "api"}}, &fakeRepository{admin: &Admin{ID: 1}}, ErrUnauthorized},
		"unknown admin": {validClaims(1), &fakeRepository{}, ErrUnauthorized},
		"revoked":       {validClaims(1), &fakeRepository{admin: &Admin{ID: 1, RevokedAt: &revokedAt}}, ErrUnauthorized},
		"storage error": {validClaims(1), &fakeRepository{err: storageErr}, storageErr},
	}

	for name, tc := range cases {
		_, err := newService(tc.verifier, tc.repository).Authenticate(context.Background(), "token")
		if !errors.Is(err, tc.want) {
			t.Errorf("%s: got %v, want %v", name, err, tc.want)
		}
	}
}

func TestSuperAdminHasAnyPermission(t *testing.T) {
	admin := &Admin{SystemRoles: []string{SuperAdminRole}}

	if !admin.HasPermission("parking.admin.tariffs.update") {
		t.Fatal("super-admin must pass any permission")
	}
}
