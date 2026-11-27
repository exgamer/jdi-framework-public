import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from parking_service.common.currency import Currency
from parking_service.domains.billing.tariff.entity import PriceLimit
from parking_service.infrastructure.postgres.uow import SqlAlchemyUnitOfWork
from parking_service.workflows.create_tariff_workflow import CreateTariffParams, CreateTariffWorkflow

pytestmark = pytest.mark.integration


class WatchingRegistry:
    """Реестр лимитов, который на каждый вызов запоминает, открыта ли транзакция хоть в одной сессии сценария."""

    def __init__(self, sessions: list[AsyncSession]) -> None:
        self.sessions = sessions
        self.in_transaction: list[bool] = []

    async def get_by_partner_id(self, partner_id: int) -> PriceLimit | None:
        self.in_transaction.append(any(s.in_transaction() for s in self.sessions))
        return None


async def test_the_registry_is_called_outside_any_transaction(connection: AsyncConnection) -> None:
    await connection.execute(text("INSERT INTO identity.partners (id, currency) VALUES (10, 'KZT')"))
    opened: list[AsyncSession] = []

    def session() -> AsyncSession:
        opened.append(AsyncSession(connection, expire_on_commit=False, join_transaction_mode="create_savepoint"))
        return opened[-1]

    registry = WatchingRegistry(opened)
    workflow = CreateTariffWorkflow(lambda: SqlAlchemyUnitOfWork(session), registry)

    tariff = await workflow.execute(
        CreateTariffParams(partner_id=10, name="Дневной", currency=Currency.KZT, grace_minutes=15, price=500)
    )

    assert registry.in_transaction == [False]  # чтение партнёра закрыто до вызова
    assert len(opened) == 2  # запись — новой единицей работы
    stored = await connection.scalar(text("SELECT name FROM billing.tariffs WHERE id = :id"), {"id": tariff.id})
    assert stored == "Дневной"
