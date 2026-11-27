"""Переходы состояния тарифа — по команде на переход."""

from contextlib import suppress

from parking_service.domains.billing.tariff.dto import PartnerScope
from parking_service.domains.billing.tariff.entity import Tariff
from parking_service.domains.billing.tariff.errors import (
    TariffInactiveError,
    TariffNotFoundError,
    TariffStateChangedError,
)
from parking_service.domains.billing.tariff.repository import TariffUnitOfWork


class SetDefaultTariff:
    """Переход «по умолчанию»: активный тариф становится тарифом по умолчанию, флаг прежнего снимается в той же транзакции;
    флаг, снятый параллельно, — не ошибка.

    Author: First Last <name@example.com>
    """

    def __init__(self, uow: TariffUnitOfWork) -> None:
        self._uow = uow

    async def execute(self, tariff_id: int, scope: PartnerScope) -> Tariff:
        tariff = await self._uow.tariffs.get_by_id(tariff_id, scope)
        if tariff is None:
            raise TariffNotFoundError
        if not tariff.can_make_default():
            raise TariffInactiveError
        if tariff.is_default:
            return tariff
        tariff.make_default()
        previous = await self._uow.tariffs.get_default_by_partner_id(tariff.partner_id)
        if previous is not None and previous.id is not None:
            with suppress(TariffStateChangedError):  # флаг снял параллельный запрос — цель достигнута
                await self._uow.tariffs.unset_default(previous.id)
        await self._uow.tariffs.make_default(tariff_id)
        await self._uow.commit()
        return tariff


class DeactivateTariff:
    """Переход «отключён»: один условный UPDATE; строка не изменилась — состояние сменил параллельный запрос (422).

    Author: First Last <name@example.com>
    """

    def __init__(self, uow: TariffUnitOfWork) -> None:
        self._uow = uow

    async def execute(self, tariff_id: int, scope: PartnerScope) -> Tariff:
        tariff = await self._uow.tariffs.get_by_id(tariff_id, scope)
        if tariff is None:
            raise TariffNotFoundError
        tariff.deactivate()
        await self._uow.tariffs.deactivate(tariff_id)
        await self._uow.commit()
        return tariff
