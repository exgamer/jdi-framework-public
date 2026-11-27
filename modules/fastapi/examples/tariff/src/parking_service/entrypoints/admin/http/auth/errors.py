"""Отказ в доступе на краю HTTP — 403."""


class AccessDeniedError(Exception):
    """Нет права на маршрут или `partner_id` вне скоупа администратора.

    Author: First Last <name@example.com>
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
