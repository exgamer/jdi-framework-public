"""Сценарии ставки НДС для маршрутов."""

from typing import Annotated

from fastapi import Depends

from parking_service.domains.billing.vatrate.repository import VatRateUnitOfWork
from parking_service.domains.billing.vatrate.service import VatRateService
from parking_service.entrypoints.http.wiring import unit_of_work


def vat_rate_service(uow: Annotated[VatRateUnitOfWork, Depends(unit_of_work, scope="function")]) -> VatRateService:
    return VatRateService(uow)
