import pytest

from parking_service.common.errors import FieldsError
from parking_service.domains.billing.vatrate.dto import NewVatRate
from parking_service.domains.billing.vatrate.errors import VatRateNotFoundError
from parking_service.domains.billing.vatrate.service import VatRateService
from tests.unit.domains.billing.vatrate.fakes import FakeVatRateUnitOfWork


async def test_create_saves_and_commits() -> None:
    uow = FakeVatRateUnitOfWork()

    vat_rate = await VatRateService(uow).create(NewVatRate(name="Стандартная", percent=12))

    assert vat_rate.id == 1
    assert uow.vat_rates.rows[1].percent == 12
    assert uow.commits == 1


async def test_create_reports_every_broken_field() -> None:
    uow = FakeVatRateUnitOfWork()

    with pytest.raises(FieldsError) as caught:
        await VatRateService(uow).create(NewVatRate(name=" ", percent=101))

    assert set(caught.value.fields) == {"name", "percent"}
    assert uow.commits == 0


async def test_missing_vat_rate_is_not_found() -> None:
    with pytest.raises(VatRateNotFoundError):
        await VatRateService(FakeVatRateUnitOfWork()).get_by_id(1)
