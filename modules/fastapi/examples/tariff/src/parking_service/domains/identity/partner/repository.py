"""Порт чтения партнёров."""

from typing import Protocol

from parking_service.domains.identity.partner.entity import Partner


class PartnerRepository(Protocol):
    """Партнёры (`identity.partners`); None — не найден.

    Author: First Last <name@example.com>
    """

    async def get_by_id(self, partner_id: int) -> Partner | None: ...
