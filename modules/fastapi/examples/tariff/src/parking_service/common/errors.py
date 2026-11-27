"""Виды ошибок сценария для клиента: не найдено, нарушение правила, ошибки полей. Домен поднимает свой подкласс вида;
код ответа по виду — одна таблица на краю (`bootstrap/errors.py`), транспорт домен не знает."""

from collections.abc import Mapping


class DomainError(Exception):
    """Ошибка сценария, которую видит клиент: `message` — текст для него.

    Author: First Last <name@example.com>
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    """Запись не найдена или вне скоупа вызывающего (чужое не отличается от несуществующего)."""


class RuleViolationError(DomainError):
    """Бизнес-правило запрещает действие при текущем состоянии."""


class FieldsError(DomainError):
    """Значения полей нарушают инварианты: поле — сообщение."""

    def __init__(self, fields: Mapping[str, str], message: str = "данные не прошли проверку") -> None:
        super().__init__(message)
        self.fields = dict(fields)
