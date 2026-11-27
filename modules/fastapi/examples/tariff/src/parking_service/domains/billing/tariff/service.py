"""Чтение и частичное обновление тарифа."""

from parking_service.domains.billing.tariff.dto import Paginated, PartnerScope, Patch, Search
from parking_service.domains.billing.tariff.entity import Tariff
from parking_service.domains.billing.tariff.errors import TariffNotFoundError
from parking_service.domains.billing.tariff.repository import TariffUnitOfWork
from parking_service.domains.billing.tariff.validator import validate_patch


class TariffService:
    """Тарифы со скоупом партнёров: чтение — со скоупом, запись — по id найденного; инварианты патча — до чтения.

    Author: First Last <name@example.com>
    """

    def __init__(self, uow: TariffUnitOfWork) -> None:
        self._uow = uow

    async def get_by_id(self, tariff_id: int, scope: PartnerScope) -> Tariff:
        tariff = await self._uow.tariffs.get_by_id(tariff_id, scope)
        if tariff is None:
            raise TariffNotFoundError
        return tariff

    async def paginated(self, search: Search) -> Paginated:
        return await self._uow.tariffs.paginated(search)

    async def update(self, tariff_id: int, scope: PartnerScope, patch: Patch) -> Tariff:
        """Пустой патч — тариф без записи."""
        validate_patch(patch)
        tariff = await self.get_by_id(tariff_id, scope)
        if patch.is_empty:
            return tariff
        updated = await self._uow.tariffs.update(tariff_id, patch)
        if updated is None:
            raise TariffNotFoundError
        await self._uow.commit()
        return updated
