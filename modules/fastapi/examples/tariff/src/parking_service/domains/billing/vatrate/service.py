"""Чтение и создание ставки НДС."""

from parking_service.domains.billing.vatrate.dto import NewVatRate
from parking_service.domains.billing.vatrate.entity import VatRate
from parking_service.domains.billing.vatrate.errors import VatRateNotFoundError
from parking_service.domains.billing.vatrate.repository import VatRateUnitOfWork
from parking_service.domains.billing.vatrate.validator import validate_new


class VatRateService:
    """Ставки НДС справочника: без скоупа партнёров, право — на маршруте.

    Author: First Last <name@example.com>
    """

    def __init__(self, uow: VatRateUnitOfWork) -> None:
        self._uow = uow

    async def get_by_id(self, vat_rate_id: int) -> VatRate:
        vat_rate = await self._uow.vat_rates.get_by_id(vat_rate_id)
        if vat_rate is None:
            raise VatRateNotFoundError
        return vat_rate

    async def create(self, params: NewVatRate) -> VatRate:
        validate_new(params)
        vat_rate = await self._uow.vat_rates.create(VatRate.new(params))
        await self._uow.commit()
        return vat_rate
