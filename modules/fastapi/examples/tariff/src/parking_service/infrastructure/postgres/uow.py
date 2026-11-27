"""Единица работы над сессией SQLAlchemy."""

from collections.abc import Callable
from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession

from parking_service.infrastructure.postgres.billing.tariff.repository import SqlAlchemyTariffRepository
from parking_service.infrastructure.postgres.billing.vatrate.repository import SqlAlchemyVatRateRepository
from parking_service.infrastructure.postgres.identity.admin.repository import SqlAlchemyAdminRepository
from parking_service.infrastructure.postgres.identity.partner.repository import SqlAlchemyPartnerRepository


class SqlAlchemyUnitOfWork:
    """Одна сессия — одна транзакция сценария: репозитории над общей сессией, фиксирует только сценарий (`commit`),
    при выходе незафиксированное откатывается и сессия закрывается. Протоколы доменов (`TariffUnitOfWork`, …) — его
    части.

    Author: First Last <name@example.com>
    """

    def __init__(self, sessions: Callable[[], AsyncSession]) -> None:
        self._session = sessions()
        self.tariffs = SqlAlchemyTariffRepository(self._session)
        self.vat_rates = SqlAlchemyVatRateRepository(self._session)
        self.admins = SqlAlchemyAdminRepository(self._session)
        self.partners = SqlAlchemyPartnerRepository(self._session)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        await self._session.rollback()  # после commit — пустая операция
        await self._session.close()

    async def commit(self) -> None:
        await self._session.commit()
