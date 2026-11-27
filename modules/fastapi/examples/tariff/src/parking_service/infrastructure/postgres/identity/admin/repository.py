"""Хранилище администраторов в Postgres."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from parking_service.domains.identity.admin.entity import Admin
from parking_service.infrastructure.postgres.identity.admin.mapper import model_to_entity
from parking_service.infrastructure.postgres.identity.admin.models import (
    AdminModel,
    AdminPartnerModel,
    AdminPermissionModel,
)


class SqlAlchemyAdminRepository:
    """Администраторы, права и партнёры в `identity.*`: запрос на метод; только чтение.

    Author: First Last <name@example.com>
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, admin_id: int) -> Admin | None:
        model = await self._session.scalar(select(AdminModel).where(AdminModel.id == admin_id))
        return None if model is None else model_to_entity(model)

    async def get_permission_names(self, admin_id: int) -> frozenset[str]:
        names = await self._session.scalars(
            select(AdminPermissionModel.permission).where(AdminPermissionModel.admin_id == admin_id)
        )
        return frozenset(names)

    async def get_allowed_partner_ids(self, admin_id: int) -> frozenset[int]:
        ids = await self._session.scalars(
            select(AdminPartnerModel.partner_id).where(AdminPartnerModel.admin_id == admin_id)
        )
        return frozenset(ids)
