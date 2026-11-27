"""Данные аутентификации администратора."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class TokenClaims:
    """Проверенные утверждения JWT: подпись, алгоритм и срок уже проверил верификатор.

    Author: First Last <name@example.com>
    """

    admin_id: int
    guard_name: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class AuthSettings:
    """Guard сервиса авторизации, токены которого принимает сервис."""

    guard_name: str
