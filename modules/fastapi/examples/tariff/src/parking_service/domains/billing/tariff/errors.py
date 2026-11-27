"""Ошибки домена тарифа — подклассы видов `common/errors.py`; код ответа задаёт таблица на краю."""

from parking_service.common.errors import NotFoundError, RuleViolationError


class TariffNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("тариф не найден")


class TariffInactiveError(RuleViolationError):
    def __init__(self) -> None:
        super().__init__("тариф отключён")


class TariffStateChangedError(RuleViolationError):
    """Условный переход не изменил строку: состояние сменил параллельный запрос."""

    def __init__(self) -> None:
        super().__init__("состояние тарифа изменилось, повторите запрос")


class DefaultTariffTakenError(RuleViolationError):
    """Уникальный индекс «один тариф по умолчанию на партнёра» отклонил запись параллельного запроса."""

    def __init__(self) -> None:
        super().__init__("у партнёра уже назначен тариф по умолчанию, повторите запрос")
