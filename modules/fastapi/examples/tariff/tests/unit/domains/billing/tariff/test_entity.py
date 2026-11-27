import pytest

from parking_service.common.currency import Currency
from parking_service.domains.billing.tariff.dto import TariffState
from parking_service.domains.billing.tariff.entity import Tariff
from parking_service.domains.billing.tariff.errors import TariffInactiveError


def restored(*, is_default: bool = False, is_active: bool = True) -> Tariff:
    return Tariff.restore(
        id=1,
        partner_id=10,
        name="Дневной",
        currency=Currency.KZT,
        grace_minutes=15,
        price=500,
        state=TariffState(is_default=is_default, is_active=is_active),
    )


def test_new_tariff_is_active_and_not_default() -> None:
    tariff = Tariff.new(partner_id=10, name="Дневной", currency=Currency.KZT, grace_minutes=0, price=500)

    assert tariff.id is None
    assert tariff.is_active
    assert not tariff.is_default


def test_make_default_sets_the_flag_of_an_active_tariff() -> None:
    tariff = restored()

    tariff.make_default()

    assert tariff.is_default


def test_inactive_tariff_cannot_become_default() -> None:
    tariff = restored(is_active=False)

    assert not tariff.can_make_default()
    with pytest.raises(TariffInactiveError):
        tariff.make_default()


def test_deactivate_clears_the_default_flag() -> None:
    tariff = restored(is_default=True)

    tariff.deactivate()

    assert not tariff.is_active
    assert not tariff.is_default


def test_deactivated_tariff_is_not_deactivated_again() -> None:
    tariff = restored(is_active=False)

    assert not tariff.can_deactivate()
    with pytest.raises(TariffInactiveError):
        tariff.deactivate()
