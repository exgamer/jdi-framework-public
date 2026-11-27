"""Создание тарифа: домены billing и identity/partner и внешний реестр лимитов."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol

from parking_service.common.currency import Currency
from parking_service.common.errors import FieldsError
from parking_service.domains.billing.tariff.entity import Tariff
from parking_service.domains.billing.tariff.repository import PriceLimitRepository, TariffRepository
from parking_service.domains.billing.tariff.validator import validate_tariff
from parking_service.domains.identity.partner.repository import PartnerRepository


@dataclass(frozen=True, slots=True)
class CreateTariffParams:
    partner_id: int
    name: str
    currency: Currency
    grace_minutes: int
    price: int


class CreateTariffUnitOfWork(Protocol):
    @property
    def tariffs(self) -> TariffRepository: ...

    @property
    def partners(self) -> PartnerRepository: ...

    async def commit(self) -> None: ...


CreateTariffUnitOfWorkFactory = Callable[[], AbstractAsyncContextManager[CreateTariffUnitOfWork]]


class CreateTariffWorkflow:
    """Новый тариф партнёра: инварианты — первыми, своя БД — до внешнего реестра; партнёр не найден или отключён — 422
    на `partner_id`; одна запись. Чтение партнёра — своя единица работы, закрыта до вызова реестра (вызов — вне
    транзакции), запись — новая единица. Партнёр, отключённый между проверкой и записью, — тариф создан (риск принят).

    Author: First Last <name@example.com>
    """

    def __init__(self, uows: CreateTariffUnitOfWorkFactory, price_limits: PriceLimitRepository) -> None:
        self._uows = uows
        self._price_limits = price_limits

    async def execute(self, params: CreateTariffParams) -> Tariff:
        tariff = Tariff.new(
            partner_id=params.partner_id,
            name=params.name,
            currency=params.currency,
            grace_minutes=params.grace_minutes,
            price=params.price,
        )
        validate_tariff(tariff)
        async with self._uows() as uow:
            partner = await uow.partners.get_by_id(params.partner_id)
        if partner is None:
            raise FieldsError({"partner_id": "партнёр не найден"})
        if not partner.is_active:
            raise FieldsError({"partner_id": "партнёр отключён"})
        if tariff.currency is not partner.currency:
            raise FieldsError({"currency": f"валюта тарифа должна совпадать с валютой партнёра ({partner.currency})"})
        limit = await self._price_limits.get_by_partner_id(params.partner_id)
        if limit is not None and tariff.price > limit.max_price:
            raise FieldsError({"price": f"цена выше лимита партнёра ({limit.max_price})"})
        async with self._uows() as uow:
            created = await uow.tariffs.create(tariff)
            await uow.commit()
        return created
