import pytest

from parking_service.common.errors import FieldsError
from parking_service.domains.billing.tariff.dto import PartnerScope, Patch, Search
from parking_service.domains.billing.tariff.errors import TariffNotFoundError
from parking_service.domains.billing.tariff.service import TariffService
from tests.fakes import FakeUnitOfWork
from tests.support import tariff_row


@pytest.fixture
def uow() -> FakeUnitOfWork:
    uow = FakeUnitOfWork()
    uow.tariffs.add(tariff_row(1, partner_id=10))
    uow.tariffs.add(tariff_row(2, partner_id=20))
    return uow


async def test_tariff_of_another_partner_is_not_found(uow: FakeUnitOfWork) -> None:
    with pytest.raises(TariffNotFoundError):
        await TariffService(uow).get_by_id(2, PartnerScope.of([10]))


async def test_empty_scope_sees_nothing(uow: FakeUnitOfWork) -> None:
    page = await TariffService(uow).paginated(Search(scope=PartnerScope(), page=1, per_page=20))

    assert page.items == []
    assert page.total == 0


async def test_update_changes_sent_fields_and_commits(uow: FakeUnitOfWork) -> None:
    updated = await TariffService(uow).update(1, PartnerScope.of([10]), Patch(grace_minutes=30))

    assert updated.grace_minutes == 30
    assert updated.name == "Тариф 1"
    assert uow.commits == 1


async def test_update_checks_invariants_before_reading(uow: FakeUnitOfWork) -> None:
    with pytest.raises(FieldsError):
        await TariffService(uow).update(999, PartnerScope.everyone(), Patch(name=""))


async def test_empty_patch_writes_nothing(uow: FakeUnitOfWork) -> None:
    await TariffService(uow).update(1, PartnerScope.everyone(), Patch())

    assert uow.commits == 0
