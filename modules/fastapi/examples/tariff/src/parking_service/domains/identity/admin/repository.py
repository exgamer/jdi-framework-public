"""Порты аутентификации администратора."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Protocol

from parking_service.domains.identity.admin.dto import TokenClaims
from parking_service.domains.identity.admin.entity import Admin


class AdminRepository(Protocol):
    """Администраторы, их права и партнёры (таблицы `identity.*`); None — не найден.

    Author: First Last <name@example.com>
    """

    async def get_by_id(self, admin_id: int) -> Admin | None: ...

    async def get_permission_names(self, admin_id: int) -> frozenset[str]: ...

    async def get_allowed_partner_ids(self, admin_id: int) -> frozenset[int]: ...


class AdminUnitOfWork(Protocol):
    @property
    def admins(self) -> AdminRepository: ...


# короткая единица аутентификации: открыта и закрыта до тела маршрута
AdminUnitOfWorkFactory = Callable[[], AbstractAsyncContextManager[AdminUnitOfWork]]


class TokenVerifier(Protocol):
    def verify(self, raw_token: str) -> TokenClaims:
        """Утверждения проверенного токена; неверный — `InvalidTokenError`."""
        ...
