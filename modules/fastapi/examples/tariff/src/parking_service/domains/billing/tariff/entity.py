"""Тариф партнёра и лимит цены из внешнего реестра."""

from dataclasses import dataclass, field
from typing import Self

from parking_service.common.currency import Currency
from parking_service.domains.billing.tariff.dto import TariffState
from parking_service.domains.billing.tariff.errors import TariffInactiveError


@dataclass(slots=True, kw_only=True)
class Tariff:
    """Тариф партнёра: цена часа и доп. время на выезд в валюте партнёра; состояние (по умолчанию, активен) меняют только
    переходы `make_default`/`deactivate`, разрешение — `can_make_default`/`can_deactivate`.

    Author: First Last <name@example.com>
    """

    id: int | None
    partner_id: int
    name: str
    currency: Currency
    # доп. время на выезд после оплаты, минуты; 0 — отключено
    grace_minutes: int
    # цена часа в минимальных единицах валюты (тиын для KZT)
    price: int
    _is_default: bool = field(default=False, init=False)
    _is_active: bool = field(default=True, init=False)

    @classmethod
    def new(cls, *, partner_id: int, name: str, currency: Currency, grace_minutes: int, price: int) -> Self:
        """Новый тариф без id: активный, не по умолчанию — флаг ставит отдельный переход."""
        return cls(
            id=None, partner_id=partner_id, name=name, currency=currency, grace_minutes=grace_minutes, price=price
        )

    @classmethod
    def restore(
        cls,
        *,
        id: int,
        partner_id: int,
        name: str,
        currency: Currency,
        grace_minutes: int,
        price: int,
        state: TariffState,
    ) -> Self:
        """Тариф из хранилища с сохранённым состоянием — только для мапперов инфраструктуры и тестов."""
        tariff = cls(
            id=id, partner_id=partner_id, name=name, currency=currency, grace_minutes=grace_minutes, price=price
        )
        tariff._is_default = state.is_default
        tariff._is_active = state.is_active
        return tariff

    @property
    def is_default(self) -> bool:
        return self._is_default

    @property
    def is_active(self) -> bool:
        return self._is_active

    def can_make_default(self) -> bool:
        """По умолчанию становится только активный тариф."""
        return self._is_active

    def make_default(self) -> None:
        if not self.can_make_default():
            raise TariffInactiveError
        self._is_default = True

    def can_deactivate(self) -> bool:
        """Отключённый тариф в работу не возвращается: повторное отключение — отказ."""
        return self._is_active

    def deactivate(self) -> None:
        """Отключение снимает и флаг «по умолчанию»: у партнёра не остаётся отключённого тарифа по умолчанию."""
        if not self.can_deactivate():
            raise TariffInactiveError
        self._is_active = False
        self._is_default = False


@dataclass(frozen=True, slots=True)
class PriceLimit:
    """Лимит цены часа партнёра из реестра cityparking; нет записи — лимита нет."""

    partner_id: int
    max_price: int
