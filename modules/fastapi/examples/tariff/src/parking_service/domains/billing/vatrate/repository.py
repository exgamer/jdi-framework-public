"""Порты домена ставки НДС."""

from typing import Protocol

from parking_service.domains.billing.vatrate.entity import VatRate


class VatRateRepository(Protocol):
    """Хранилище ставок НДС; None — не найдено. Не фиксирует транзакцию.

    Author: First Last <name@example.com>
    """

    async def get_by_id(self, vat_rate_id: int) -> VatRate | None: ...

    async def create(self, vat_rate: VatRate) -> VatRate: ...


class VatRateUnitOfWork(Protocol):
    @property
    def vat_rates(self) -> VatRateRepository: ...

    async def commit(self) -> None: ...
