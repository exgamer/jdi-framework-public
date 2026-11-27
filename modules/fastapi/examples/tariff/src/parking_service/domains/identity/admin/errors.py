"""Ошибки аутентификации администратора: ответ — 401 без подробностей, причина — в лог."""


class AuthenticationError(Exception):
    """Запрос без действующего администратора.

    Author: First Last <name@example.com>
    """


class InvalidTokenError(AuthenticationError):
    """Токен не прошёл проверку подписи, алгоритма, срока или формата."""


class UnauthorizedError(AuthenticationError):
    """Токен верный, но guard чужой или администратор не найден либо отозван."""
