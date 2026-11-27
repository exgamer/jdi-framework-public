import pytest

from parking_service.domains.billing.tariff.commands import DeactivateTariff, SetDefaultTariff
from parking_service.domains.billing.tariff.dto import PartnerScope
from parking_service.domains.billing.tariff.errors import (
    TariffInactiveError,
    TariffNotFoundError,
    TariffStateChangedError,
)
from tests.fakes import FakeUnitOfWork, InMemoryTariffRepository
from tests.support import tariff_row

ALL = PartnerScope.everyone()


async def test_set_default_moves_the_flag_in_one_commit() -> None:
    uow = FakeUnitOfWork()
    uow.tariffs.add(tariff_row(1, is_default=True))
    uow.tariffs.add(tariff_row(2))

    tariff = await SetDefaultTariff(uow).execute(2, ALL)

    assert tariff.is_default
    assert not uow.tariffs.rows[1].is_default
    assert uow.tariffs.rows[2].is_default
    assert uow.commits == 1


async def test_already_default_tariff_is_returned_without_writing() -> None:
    uow = FakeUnitOfWork()
    uow.tariffs.add(tariff_row(1, is_default=True))

    tariff = await SetDefaultTariff(uow).execute(1, ALL)

    assert tariff.is_default
    assert uow.commits == 0


async def test_inactive_tariff_cannot_become_default() -> None:
    uow = FakeUnitOfWork()
    uow.tariffs.add(tariff_row(1, is_active=False))

    with pytest.raises(TariffInactiveError):
        await SetDefaultTariff(uow).execute(1, ALL)


async def test_set_default_of_a_foreign_tariff_is_not_found() -> None:
    uow = FakeUnitOfWork()
    uow.tariffs.add(tariff_row(1, partner_id=20))

    with pytest.raises(TariffNotFoundError):
        await SetDefaultTariff(uow).execute(1, PartnerScope.of([10]))


async def test_deactivate_writes_once() -> None:
    uow = FakeUnitOfWork()
    uow.tariffs.add(tariff_row(1, is_default=True))

    tariff = await DeactivateTariff(uow).execute(1, ALL)

    assert not tariff.is_active
    assert not uow.tariffs.rows[1].is_active
    assert uow.commits == 1


async def test_deactivate_of_a_deactivated_tariff_is_refused() -> None:
    uow = FakeUnitOfWork()
    uow.tariffs.add(tariff_row(1, is_active=False))

    with pytest.raises(TariffInactiveError):
        await DeactivateTariff(uow).execute(1, ALL)


class DeactivatedMeanwhile(InMemoryTariffRepository):
    """Запрос-соперник отключил тариф между чтением и условной записью."""

    async def deactivate(self, tariff_id: int) -> None:
        raise TariffStateChangedError


async def test_concurrent_deactivation_is_a_state_change() -> None:
    uow = FakeUnitOfWork()
    uow.tariffs = DeactivatedMeanwhile()
    uow.tariffs.add(tariff_row(1))

    with pytest.raises(TariffStateChangedError):
        await DeactivateTariff(uow).execute(1, ALL)
    assert uow.commits == 0
