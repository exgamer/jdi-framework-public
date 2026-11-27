"""Хранилище ставок НДС в Postgres."""

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from parking_service.domains.billing.vatrate.entity import VatRate
from parking_service.infrastructure.postgres.billing.vatrate.mapper import model_to_entity
from parking_service.infrastructure.postgres.billing.vatrate.models import VatRateModel


class SqlAlchemyVatRateRepository:
    """Ставки НДС в `billing.vat_rates`: запрос на метод; не фиксирует.

    Author: First Last <name@example.com>
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, vat_rate_id: int) -> VatRate | None:
        model = await self._session.scalar(select(VatRateModel).where(VatRateModel.id == vat_rate_id))
        return None if model is None else model_to_entity(model)

    async def create(self, vat_rate: VatRate) -> VatRate:
        models = await self._session.scalars(
            insert(VatRateModel).values(name=vat_rate.name, percent=vat_rate.percent).returning(VatRateModel)
        )
        return model_to_entity(models.one())
