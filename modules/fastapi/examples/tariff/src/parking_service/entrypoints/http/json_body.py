"""Тело запроса — один JSON-объект: не JSON — 415, не объект или повтор ключа — 400 (размер — `BodyLimitMiddleware`)."""

import json
from email.message import Message

from fastapi import Request


class BodyFormatError(Exception):
    """Тело не один JSON-объект без повторов ключей — 400."""


class MediaTypeError(Exception):
    """Тело не `application/json` — 415."""


def _reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise BodyFormatError("repeated key")
    return dict(pairs)


def _is_json(content_type: str | None) -> bool:
    if not content_type:
        return False
    message = Message()
    message["content-type"] = content_type
    subtype = message.get_content_subtype()
    return message.get_content_maintype() == "application" and (subtype == "json" or subtype.endswith("+json"))


async def require_json(request: Request) -> None:
    """Зависимость маршрутов с телом: проверка до разбора полей — повтор ключа не проходит молча (последний не побеждает)."""
    if not _is_json(request.headers.get("content-type")):
        raise MediaTypeError
    try:
        body = json.loads(await request.body(), object_pairs_hook=_reject_duplicates)
    except ValueError as err:  # JSONDecodeError и неверный UTF-8 — тоже ValueError
        raise BodyFormatError("not JSON") from err
    if not isinstance(body, dict):
        raise BodyFormatError("not an object")
