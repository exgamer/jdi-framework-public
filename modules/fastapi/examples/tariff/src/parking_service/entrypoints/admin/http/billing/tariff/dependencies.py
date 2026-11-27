"""Сценарии тарифа для маршрутов: из единицы работы запроса, фабрики единиц работы и реестра лимитов."""

from typing import Annotated

from fastapi import Depends

from parking_service.domains.billing.tariff.commands import DeactivateTariff, SetDefaultTariff
from parking_service.domains.billing.tariff.repository import PriceLimitRepository, TariffUnitOfWork
from parking_service.domains.billing.tariff.service import TariffService
from parking_service.entrypoints.http.wiring import not_wired, unit_of_work, unit_of_work_factory
from parking_service.workflows.create_tariff_workflow import CreateTariffUnitOfWorkFactory, CreateTariffWorkflow

TariffUow = Annotated[TariffUnitOfWork, Depends(unit_of_work, scope="function")]


def price_limit_repository() -> PriceLimitRepository:
    not_wired("price_limit_repository")


def tariff_service(uow: TariffUow) -> TariffService:
    return TariffService(uow)


def set_default_tariff(uow: TariffUow) -> SetDefaultTariff:
    return SetDefaultTariff(uow)


def deactivate_tariff(uow: TariffUow) -> DeactivateTariff:
    return DeactivateTariff(uow)


def create_tariff_workflow(
    uows: Annotated[CreateTariffUnitOfWorkFactory, Depends(unit_of_work_factory)],
    price_limits: Annotated[PriceLimitRepository, Depends(price_limit_repository)],
) -> CreateTariffWorkflow:
    return CreateTariffWorkflow(uows, price_limits)
