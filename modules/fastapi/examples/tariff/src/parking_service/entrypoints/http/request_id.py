"""Идентификатор запроса: принятый `X-Request-ID` или новый; в контексте задачи — для лога и исходящих вызовов."""

import re
import uuid
from contextvars import ContextVar

HEADER = "X-Request-ID"
VALID = re.compile(r"[A-Za-z0-9._-]{1,128}")

_current: ContextVar[str | None] = ContextVar("request_id", default=None)


def accept_or_create(value: str | None) -> str:
    """Входящий идентификатор допустимой формы или новый UUID: чужая строка не попадает в лог и заголовки как есть."""
    return value if value and VALID.fullmatch(value) else uuid.uuid4().hex


def bind(value: str) -> None:
    _current.set(value)


def current_request_id() -> str | None:
    return _current.get()
