"""Администратор панели: роли, права и партнёры."""

from dataclasses import dataclass, field
from datetime import datetime

from parking_service.domains.identity.admin.enums import SystemRole


@dataclass(frozen=True, slots=True, kw_only=True)
class Admin:
    """Администратор: супер-администратор имеет все права и всех партнёров, остальные — свои права и партнёров.

    Author: First Last <name@example.com>
    """

    id: int
    system_roles: frozenset[SystemRole] = field(default_factory=frozenset)
    permissions: frozenset[str] = field(default_factory=frozenset)
    allowed_partner_ids: frozenset[int] = field(default_factory=frozenset)
    revoked_at: datetime | None = None

    @property
    def is_super_admin(self) -> bool:
        return SystemRole.SUPER_ADMIN in self.system_roles

    def has_permission(self, permission: str) -> bool:
        return self.is_super_admin or permission in self.permissions
