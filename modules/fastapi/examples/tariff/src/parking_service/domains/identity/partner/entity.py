"""Партнёр — чужой домен для billing: только чтение."""

from dataclasses import dataclass

from parking_service.common.currency import Currency


@dataclass(frozen=True, slots=True, kw_only=True)
class Partner:
    """Партнёр парковок: активность и валюта расчётов — то, что нужно сценарию создания тарифа.

    Author: First Last <name@example.com>
    """

    id: int
    is_active: bool
    currency: Currency
