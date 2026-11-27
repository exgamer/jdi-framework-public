"""Данные сценариев ставки НДС."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NewVatRate:
    """Поля новой ставки до проверки инвариантов.

    Author: First Last <name@example.com>
    """

    name: str
    percent: int
