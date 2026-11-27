"""Хранилище тарифов в Postgres."""

from typing import Any

from sqlalchemy import ColumnElement, func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from parking_service.common.unset import UNSET
from parking_service.domains.billing.tariff.dto import Paginated, PartnerScope, Patch, Search
from parking_service.domains.billing.tariff.entity import Tariff
from parking_service.domains.billing.tariff.errors import DefaultTariffTakenError, TariffStateChangedError
from parking_service.infrastructure.postgres.billing.tariff.mapper import model_to_entity
from parking_service.infrastructure.postgres.billing.tariff.models import DEFAULT_TARIFF_UNIQUE_INDEX, TariffModel
from parking_service.infrastructure.postgres.errors import violated_constraint


def in_scope(scope: PartnerScope) -> list[ColumnElement[bool]]:
    """Условие скоупа в WHERE: «все» — без условия, иначе — партнёры скоупа (пустой скоуп до запроса не доходит)."""
    return [] if scope.all_partners else [TariffModel.partner_id.in_(sorted(scope.ids))]


class SqlAlchemyTariffRepository:
    """Тарифы в `billing.tariffs`: запрос на метод, скоуп — в WHERE, пустой скоуп — без запроса; переходы — условный
    UPDATE (0 строк — `TariffStateChangedError`), занятый уникальный индекс — `DefaultTariffTakenError`. Не фиксирует.

    Author: First Last <name@example.com>
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, tariff_id: int, scope: PartnerScope) -> Tariff | None:
        if scope.is_empty:
            return None
        model = await self._session.scalar(select(TariffModel).where(TariffModel.id == tariff_id, *in_scope(scope)))
        return None if model is None else model_to_entity(model)

    async def get_default_by_partner_id(self, partner_id: int) -> Tariff | None:
        model = await self._session.scalar(
            select(TariffModel).where(TariffModel.partner_id == partner_id, TariffModel.is_default)
        )
        return None if model is None else model_to_entity(model)

    async def paginated(self, search: Search) -> Paginated:
        if search.scope.is_empty:
            return Paginated(items=[], total=0)
        where = in_scope(search.scope)
        if search.partner_id is not None:
            where.append(TariffModel.partner_id == search.partner_id)
        total = await self._session.scalar(select(func.count()).select_from(TariffModel).where(*where))
        models = await self._session.scalars(
            select(TariffModel)
            .where(*where)
            .order_by(TariffModel.id.desc())
            .limit(search.per_page)
            .offset((search.page - 1) * search.per_page)
        )
        return Paginated(items=[model_to_entity(m) for m in models], total=total or 0)

    async def create(self, tariff: Tariff) -> Tariff:
        models = await self._session.scalars(
            insert(TariffModel)
            .values(
                partner_id=tariff.partner_id,
                name=tariff.name,
                currency=tariff.currency.value,
                grace_minutes=tariff.grace_minutes,
                price=tariff.price,
                is_default=tariff.is_default,
                is_active=tariff.is_active,
            )
            .returning(TariffModel)
        )
        return model_to_entity(models.one())

    async def update(self, tariff_id: int, patch: Patch) -> Tariff | None:
        values: dict[str, Any] = {"updated_at": func.now()}
        if patch.name is not UNSET:
            values["name"] = patch.name
        if patch.grace_minutes is not UNSET:
            values["grace_minutes"] = patch.grace_minutes
        model = await self._session.scalar(
            update(TariffModel)
            .where(TariffModel.id == tariff_id)
            .values(values)
            .returning(TariffModel)
            .execution_options(populate_existing=True)
        )
        return None if model is None else model_to_entity(model)

    async def make_default(self, tariff_id: int) -> None:
        try:
            changed = await self._session.scalar(
                update(TariffModel)
                .where(TariffModel.id == tariff_id, TariffModel.is_active, ~TariffModel.is_default)
                .values(is_default=True, updated_at=func.now())
                .returning(TariffModel.id)
                .execution_options(synchronize_session=False)
            )
        except IntegrityError as err:
            if violated_constraint(err) == DEFAULT_TARIFF_UNIQUE_INDEX:
                raise DefaultTariffTakenError from err
            raise
        if changed is None:
            raise TariffStateChangedError

    async def unset_default(self, tariff_id: int) -> None:
        changed = await self._session.scalar(
            update(TariffModel)
            .where(TariffModel.id == tariff_id, TariffModel.is_default)
            .values(is_default=False, updated_at=func.now())
            .returning(TariffModel.id)
            .execution_options(synchronize_session=False)
        )
        if changed is None:
            raise TariffStateChangedError

    async def deactivate(self, tariff_id: int) -> None:
        changed = await self._session.scalar(
            update(TariffModel)
            .where(TariffModel.id == tariff_id, TariffModel.is_active)
            .values(is_active=False, is_default=False, updated_at=func.now())
            .returning(TariffModel.id)
            .execution_options(synchronize_session=False)
        )
        if changed is None:
            raise TariffStateChangedError
