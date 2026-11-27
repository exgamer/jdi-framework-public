"""Ставка НДС — справочник без владельца."""

from dataclasses import dataclass
from typing import Self

from parking_service.domains.billing.vatrate.dto import NewVatRate


@dataclass(frozen=True, slots=True, kw_only=True)
class VatRate:
    """Ставка НДС справочника: без состояния и переходов, общая для всех партнёров.

    Author: First Last <name@example.com>
    """

    id: int | None
    name: str
    # ставка в целых процентах
    percent: int

    @classmethod
    def new(cls, params: NewVatRate) -> Self:
        return cls(id=None, name=params.name, percent=params.percent)
