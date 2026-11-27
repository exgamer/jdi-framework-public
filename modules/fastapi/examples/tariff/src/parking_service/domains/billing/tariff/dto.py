"""Данные сценариев тарифа: скоуп партнёров, поиск, страница, частичное обновление, сохранённое состояние."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from parking_service.common.unset import UNSET, Unset

if TYPE_CHECKING:
    from parking_service.domains.billing.tariff.entity import Tariff


@dataclass(frozen=True, slots=True)
class PartnerScope:
    """Партнёры, чьи тарифы видит вызывающий: значение по умолчанию — никого; «все» — только явно, `everyone()`.

    Author: First Last <name@example.com>
    """

    all_partners: bool = False
    ids: frozenset[int] = field(default_factory=frozenset)

    @classmethod
    def everyone(cls) -> PartnerScope:
        return cls(all_partners=True)

    @classmethod
    def of(cls, ids: Iterable[int]) -> PartnerScope:
        return cls(ids=frozenset(ids))

    def allows(self, partner_id: int) -> bool:
        return self.all_partners or partner_id in self.ids

    @property
    def is_empty(self) -> bool:
        return not self.all_partners and not self.ids


@dataclass(frozen=True, slots=True)
class Search:
    """Фильтр и страница списка; `partner_id` None — все партнёры скоупа."""

    scope: PartnerScope
    page: int
    per_page: int
    partner_id: int | None = None


@dataclass(frozen=True, slots=True)
class Paginated:
    items: list[Tariff]
    total: int


@dataclass(frozen=True, slots=True)
class Patch:
    """Частичное обновление: `UNSET` — поле не прислано и не меняется."""

    name: str | Unset = UNSET
    grace_minutes: int | Unset = UNSET

    @property
    def is_empty(self) -> bool:
        return self.name is UNSET and self.grace_minutes is UNSET


@dataclass(frozen=True, slots=True)
class TariffState:
    """Состояние тарифа из хранилища — по именованным полям."""

    is_default: bool
    is_active: bool
