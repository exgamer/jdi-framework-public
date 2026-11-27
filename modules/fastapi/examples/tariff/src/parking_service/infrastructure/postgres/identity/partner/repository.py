"""Хранилище партнёров в Postgres — только чтение."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from parking_service.domains.identity.partner.entity import Partner
from parking_service.infrastructure.postgres.identity.partner.mapper import model_to_entity
from parking_service.infrastructure.postgres.identity.partner.models import PartnerModel


class SqlAlchemyPartnerRepository:
    """Партнёры в `identity.partners`.

    Author: First Last <name@example.com>
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, partner_id: int) -> Partner | None:
        model = await self._session.scalar(select(PartnerModel).where(PartnerModel.id == partner_id))
        return None if model is None else model_to_entity(model)
