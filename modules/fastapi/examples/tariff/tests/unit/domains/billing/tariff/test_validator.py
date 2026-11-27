import pytest

from parking_service.common.currency import Currency
from parking_service.common.errors import FieldsError
from parking_service.domains.billing.tariff.dto import Patch
from parking_service.domains.billing.tariff.entity import Tariff
from parking_service.domains.billing.tariff.validator import validate_patch, validate_tariff


def test_every_broken_field_is_reported_at_once() -> None:
    tariff = Tariff.new(partner_id=10, name="  ", currency=Currency.KZT, grace_minutes=1441, price=0)

    with pytest.raises(FieldsError) as caught:
        validate_tariff(tariff)

    assert set(caught.value.fields) == {"name", "price", "grace_minutes"}


def test_valid_tariff_passes() -> None:
    validate_tariff(Tariff.new(partner_id=10, name="Дневной", currency=Currency.KZT, grace_minutes=1440, price=1))


def test_patch_checks_only_sent_fields() -> None:
    validate_patch(Patch())

    with pytest.raises(FieldsError) as caught:
        validate_patch(Patch(name=" "))

    assert caught.value.fields == {"name": "название не может быть пустым"}
