"""Валюта расчётов — общий словарь доменов billing и identity: тариф и партнёр сравнивают валюту по члену перечисления."""

from enum import StrEnum


class Currency(StrEnum):
    """Валюта расчётов партнёра; код ISO 4217.

    Author: First Last <name@example.com>
    """

    KZT = "KZT"
    RUB = "RUB"
    USD = "USD"
