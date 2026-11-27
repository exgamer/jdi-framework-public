from datetime import UTC, datetime, timedelta

import pytest

from parking_service.domains.identity.admin.dto import AuthSettings, TokenClaims
from parking_service.domains.identity.admin.entity import Admin
from parking_service.domains.identity.admin.errors import UnauthorizedError
from parking_service.domains.identity.admin.service import AdminAuthService
from tests.fakes import FakeUnitOfWork


class FixedVerifier:
    def __init__(self, admin_id: int = 1, guard: str = "admin-api") -> None:
        self.claims = TokenClaims(
            admin_id=admin_id, guard_name=guard, expires_at=datetime.now(UTC) + timedelta(minutes=5)
        )

    def verify(self, raw_token: str) -> TokenClaims:
        return self.claims


def service(uow: FakeUnitOfWork, verifier: FixedVerifier) -> AdminAuthService:
    return AdminAuthService(verifier, lambda: uow, AuthSettings(guard_name="admin-api"))


async def test_authenticate_loads_permissions_and_partners() -> None:
    uow = FakeUnitOfWork()
    uow.admins.rows[1] = Admin(id=1, permissions=frozenset({"p"}), allowed_partner_ids=frozenset({10}))

    admin = await service(uow, FixedVerifier()).authenticate("token")

    assert admin.permissions == {"p"}
    assert admin.allowed_partner_ids == {10}
    assert uow.open == 0  # своя единица работы закрыта до тела маршрута


async def test_foreign_guard_is_refused() -> None:
    uow = FakeUnitOfWork()
    uow.admins.rows[1] = Admin(id=1)

    with pytest.raises(UnauthorizedError):
        await service(uow, FixedVerifier(guard="other")).authenticate("token")


async def test_revoked_admin_is_refused() -> None:
    uow = FakeUnitOfWork()
    uow.admins.rows[1] = Admin(id=1, revoked_at=datetime.now(UTC))

    with pytest.raises(UnauthorizedError):
        await service(uow, FixedVerifier()).authenticate("token")
