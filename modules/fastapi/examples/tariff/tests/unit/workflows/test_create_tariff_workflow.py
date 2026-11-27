import pytest

from parking_service.common.currency import Currency
from parking_service.common.errors import FieldsError
from parking_service.domains.billing.tariff.entity import PriceLimit
from parking_service.domains.identity.partner.entity import Partner
from parking_service.workflows.create_tariff_workflow import CreateTariffParams, CreateTariffWorkflow
from tests.fakes import FakePriceLimitRepository, FakeUnitOfWork


def params(partner_id: int = 10, currency: Currency = Currency.KZT, price: int = 500) -> CreateTariffParams:
    return CreateTariffParams(partner_id=partner_id, name="Дневной", currency=currency, grace_minutes=15, price=price)


@pytest.fixture
def uow() -> FakeUnitOfWork:
    uow = FakeUnitOfWork()
    uow.partners.rows[10] = Partner(id=10, is_active=True, currency=Currency.KZT)
    uow.partners.rows[20] = Partner(id=20, is_active=False, currency=Currency.KZT)
    return uow


async def test_creates_an_active_tariff_and_commits_once(uow: FakeUnitOfWork) -> None:
    tariff = await CreateTariffWorkflow(lambda: uow, FakePriceLimitRepository()).execute(params())

    assert tariff.id == 1
    assert tariff.is_active
    assert not tariff.is_default
    assert uow.commits == 1


async def test_the_registry_is_called_with_no_unit_of_work_open(uow: FakeUnitOfWork) -> None:
    limits = FakePriceLimitRepository(watch=uow)

    await CreateTariffWorkflow(lambda: uow, limits).execute(params())

    assert limits.open_at_call == [0]  # чтение закрыто до вызова, запись — после
    assert uow.commits == 1


@pytest.mark.parametrize(
    ("partner_id", "message"), [(99, "партнёр не найден"), (20, "партнёр отключён")], ids=["missing", "inactive"]
)
async def test_missing_or_inactive_partner_is_a_field_error(uow: FakeUnitOfWork, partner_id: int, message: str) -> None:
    limits = FakePriceLimitRepository()

    with pytest.raises(FieldsError) as caught:
        await CreateTariffWorkflow(lambda: uow, limits).execute(params(partner_id=partner_id))

    assert caught.value.fields == {"partner_id": message}
    assert limits.calls == []  # своя БД — до внешнего реестра
    assert uow.commits == 0


async def test_currency_must_match_the_partner(uow: FakeUnitOfWork) -> None:
    with pytest.raises(FieldsError) as caught:
        await CreateTariffWorkflow(lambda: uow, FakePriceLimitRepository()).execute(params(currency=Currency.USD))

    assert set(caught.value.fields) == {"currency"}


async def test_price_above_the_partner_limit_is_refused(uow: FakeUnitOfWork) -> None:
    limits = FakePriceLimitRepository(limits={10: PriceLimit(partner_id=10, max_price=400)})

    with pytest.raises(FieldsError) as caught:
        await CreateTariffWorkflow(lambda: uow, limits).execute(params(price=500))

    assert set(caught.value.fields) == {"price"}
    assert uow.tariffs.rows == {}


async def test_invariants_are_checked_before_any_read(uow: FakeUnitOfWork) -> None:
    limits = FakePriceLimitRepository()

    with pytest.raises(FieldsError):
        await CreateTariffWorkflow(lambda: uow, limits).execute(params(partner_id=99, price=0))

    assert limits.calls == []
