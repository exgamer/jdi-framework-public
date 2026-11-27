"""Системные роли администратора."""

from enum import StrEnum


class SystemRole(StrEnum):
    """Роль из `identity.admins.system_roles`; неизвестная роль из хранилища отбрасывается маппером.

    Author: First Last <name@example.com>
    """

    SUPER_ADMIN = "super-admin"
