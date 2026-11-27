import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from parking_service.common.currency import Currency
from parking_service.domains.billing.tariff.dto import PartnerScope, Patch, Search
from parking_service.domains.billing.tariff.entity import Tariff
from parking_service.domains.billing.tariff.errors import DefaultTariffTakenError, TariffStateChangedError
from parking_service.infrastructure.postgres.billing.tariff.repository import SqlAlchemyTariffRepository

pytestmark = pytest.mark.integration


@pytest.fixture
async def repository(session: AsyncSession) -> SqlAlchemyTariffRepository:
    await session.execute(text("INSERT INTO identity.partners (id, currency) VALUES (10, 'KZT'), (20, 'KZT')"))
    return SqlAlchemyTariffRepository(session)


def new(partner_id: int = 10, name: str = "Дневной") -> Tariff:
    return Tariff.new(partner_id=partner_id, name=name, currency=Currency.KZT, grace_minutes=15, price=500)


async def test_scope_is_applied_in_the_query(repository: SqlAlchemyTariffRepository) -> None:
    own = await repository.create(new(10))
    foreign = await repository.create(new(20))
    assert own.id is not None
    assert foreign.id is not None

    assert await repository.get_by_id(own.id, PartnerScope.of([10])) is not None
    assert await repository.get_by_id(foreign.id, PartnerScope.of([10])) is None
    assert await repository.get_by_id(foreign.id, PartnerScope()) is None


async def test_page_is_newest_first_with_total(repository: SqlAlchemyTariffRepository) -> None:
    ids = [(await repository.create(new(10, f"t{i}"))).id for i in range(3)]
    await repository.create(new(20))

    page = await repository.paginated(Search(scope=PartnerScope.everyone(), page=1, per_page=2, partner_id=10))

    assert [t.id for t in page.items] == ids[::-1][:2]
    assert page.total == 3


async def test_update_changes_only_sent_fields(repository: SqlAlchemyTariffRepository) -> None:
    created = await repository.create(new())
    assert created.id is not None

    updated = await repository.update(created.id, Patch(grace_minutes=60))

    assert updated is not None
    assert (updated.name, updated.grace_minutes) == ("Дневной", 60)


async def test_transitions_are_conditional(repository: SqlAlchemyTariffRepository) -> None:
    created = await repository.create(new())
    assert created.id is not None

    await repository.make_default(created.id)
    with pytest.raises(TariffStateChangedError):
        await repository.make_default(created.id)
    await repository.deactivate(created.id)
    with pytest.raises(TariffStateChangedError):
        await repository.deactivate(created.id)


async def test_second_default_of_a_partner_violates_the_unique_index(
    session: AsyncSession, repository: SqlAlchemyTariffRepository
) -> None:
    first = await repository.create(new())
    second = await repository.create(new())
    assert first.id is not None
    assert second.id is not None
    await repository.make_default(first.id)

    with pytest.raises(DefaultTariffTakenError):
        async with session.begin_nested():
            await repository.make_default(second.id)
