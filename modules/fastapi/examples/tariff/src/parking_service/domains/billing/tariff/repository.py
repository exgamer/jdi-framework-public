"""Порты домена тарифа — протоколы у потребителя: хранилище, единица работы, внешний реестр лимитов."""

from typing import Protocol

from parking_service.domains.billing.tariff.dto import Paginated, PartnerScope, Patch, Search
from parking_service.domains.billing.tariff.entity import PriceLimit, Tariff


class TariffRepository(Protocol):
    """Хранилище тарифов: чтение со скоупом, запись по id; None — не найдено. Не фиксирует транзакцию.

    Author: First Last <name@example.com>
    """

    async def get_by_id(self, tariff_id: int, scope: PartnerScope) -> Tariff | None: ...

    async def get_default_by_partner_id(self, partner_id: int) -> Tariff | None: ...

    async def paginated(self, search: Search) -> Paginated: ...

    async def create(self, tariff: Tariff) -> Tariff: ...

    async def update(self, tariff_id: int, patch: Patch) -> Tariff | None: ...

    async def make_default(self, tariff_id: int) -> None:
        """Условный переход: 0 строк — `TariffStateChangedError`, занятый индекс — `DefaultTariffTakenError`."""
        ...

    async def unset_default(self, tariff_id: int) -> None: ...

    async def deactivate(self, tariff_id: int) -> None: ...


class TariffUnitOfWork(Protocol):
    """Одна транзакция сценария: сценарий фиксирует её сам, незафиксированное откатывается при выходе."""

    @property
    def tariffs(self) -> TariffRepository: ...

    async def commit(self) -> None: ...


class PriceLimitRepository(Protocol):
    """Реестр лимитов цен cityparking; None — лимит партнёру не задан."""

    async def get_by_partner_id(self, partner_id: int) -> PriceLimit | None: ...
