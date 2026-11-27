import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from parking_service.common.currency import Currency
from parking_service.domains.identity.admin.enums import SystemRole
from parking_service.infrastructure.postgres.identity.admin.repository import SqlAlchemyAdminRepository
from parking_service.infrastructure.postgres.identity.partner.repository import SqlAlchemyPartnerRepository

pytestmark = pytest.mark.integration


async def test_admin_roles_permissions_and_partners(session: AsyncSession) -> None:
    await session.execute(text("INSERT INTO identity.partners (id, currency) VALUES (10, 'KZT')"))
    await session.execute(text("""INSERT INTO identity.admins (id, system_roles) VALUES (1, '["super-admin", "x"]')"""))
    await session.execute(text("INSERT INTO identity.admin_permissions VALUES (1, 'parking.admin.tariffs.view')"))
    await session.execute(text("INSERT INTO identity.admin_partners VALUES (1, 10)"))
    repository = SqlAlchemyAdminRepository(session)

    admin = await repository.get_by_id(1)

    assert admin is not None
    assert admin.system_roles == {SystemRole.SUPER_ADMIN}
    assert await repository.get_permission_names(1) == {"parking.admin.tariffs.view"}
    assert await repository.get_allowed_partner_ids(1) == {10}
    assert await repository.get_by_id(2) is None


async def test_partner_is_read(session: AsyncSession) -> None:
    await session.execute(text("INSERT INTO identity.partners (id, is_active, currency) VALUES (10, false, 'RUB')"))

    partner = await SqlAlchemyPartnerRepository(session).get_by_id(10)

    assert partner is not None
    assert (partner.is_active, partner.currency) == (False, Currency.RUB)
