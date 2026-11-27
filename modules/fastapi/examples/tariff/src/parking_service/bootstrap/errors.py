"""Одна таблица «ошибка → ответ»: виды ошибок домена, аутентификация, доступ, тело, внешние сервисы, ошибки
маршрутизации и проверки полей — в формате `{"error": {"code", "message", "fields"}}`; непойманная — 500 в
`RequestContextMiddleware`."""

import re
from collections.abc import Awaitable, Callable, Iterable, Sequence

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.status import HTTP_405_METHOD_NOT_ALLOWED

from parking_service.common.errors import DomainError, FieldsError, NotFoundError
from parking_service.domains.identity.admin.errors import AuthenticationError
from parking_service.entrypoints.admin.http.auth.errors import AccessDeniedError
from parking_service.entrypoints.http.json_body import BodyFormatError, MediaTypeError
from parking_service.entrypoints.http.responses import error_response
from parking_service.infrastructure.http.client import UpstreamError, UpstreamTimeoutError, UpstreamUnavailableError

log = structlog.get_logger("errors")

BODY_MESSAGE = "тело запроса — один JSON-объект"
FIELD_MESSAGES = {
    "missing": "обязательное поле",
    "extra_forbidden": "неизвестное поле",
    "int_type": "должно быть целым числом",
    "int_parsing": "должно быть целым числом",
    "int_from_float": "должно быть целым числом",
    "string_type": "должно быть строкой",
    "bool_type": "должно быть true или false",
    "enum": "недопустимое значение",
    "string_too_short": "не может быть пустым",
    "string_too_long": "слишком длинное значение",
    "greater_than": "значение вне диапазона",
    "greater_than_equal": "значение вне диапазона",
    "less_than": "значение вне диапазона",
    "less_than_equal": "значение вне диапазона",
}
STATUS_MESSAGES = {404: "маршрут не найден", 405: "метод не поддерживается"}


def field_errors(errors: Sequence[object]) -> dict[str, str] | None:
    """Поле — сообщение по виду ошибки pydantic; ошибка всего тела (не объект, пусто, не JSON) — None (400)."""
    fields: dict[str, str] = {}
    for error in errors:
        if not isinstance(error, dict):
            continue
        loc = tuple(error.get("loc", ()))
        if loc in {("body",), ()} or error.get("type") == "json_invalid":
            return None
        kind = str(error.get("type", ""))
        fields.setdefault(str(loc[-1]), FIELD_MESSAGES.get(kind) or str(error.get("msg", "неверное значение")))
    return fields


def route_methods(routes: Iterable[object], path: str) -> set[str]:
    """Методы маршрутов пути, включая маршруты подключённых роутеров (`include_router`)."""
    methods: set[str] = set()
    for route in routes:
        nested = getattr(getattr(route, "original_router", None), "routes", None)
        if nested is not None:
            methods |= route_methods(nested, path)
            continue
        regex = getattr(route, "path_regex", None)
        if isinstance(regex, re.Pattern) and regex.match(path):
            methods |= set(getattr(route, "methods", None) or ())
    return methods


def allowed_methods(request: Request) -> str:
    """`Allow` для 405: методы всех маршрутов пути (по умолчанию назван только первый совпавший)."""
    methods = route_methods(request.app.router.routes, request.url.path)
    if "GET" in methods:
        methods.add("HEAD")
    return ", ".join(sorted(methods))


async def domain_error(_: Request, err: Exception) -> Response:
    if isinstance(err, FieldsError):
        return error_response(422, err.message, err.fields)
    status = 404 if isinstance(err, NotFoundError) else 422
    return error_response(status, err.message if isinstance(err, DomainError) else "")


async def authentication_error(_: Request, err: Exception) -> Response:
    log.info("unauthenticated", reason=str(err))
    return error_response(401, "требуется аутентификация")


async def access_denied(_: Request, err: Exception) -> Response:
    return error_response(403, err.message if isinstance(err, AccessDeniedError) else "доступ запрещён")


async def body_format(_: Request, __: Exception) -> Response:
    return error_response(400, BODY_MESSAGE)


async def media_type(_: Request, __: Exception) -> Response:
    return error_response(415, "тело запроса — только application/json")


async def upstream_error(_: Request, err: Exception) -> Response:
    status = 504 if isinstance(err, UpstreamTimeoutError) else 503 if isinstance(err, UpstreamUnavailableError) else 502
    log.warning("upstream failed", error=f"{type(err).__name__}: {err}", error_report=True)
    return error_response(status, "внешний сервис не ответил, повторите запрос позже")


async def validation_error(_: Request, err: Exception) -> Response:
    fields = field_errors(err.errors() if isinstance(err, RequestValidationError) else [])
    if fields is None:
        return error_response(400, BODY_MESSAGE)
    return error_response(422, "данные не прошли проверку", fields)


async def http_error(request: Request, err: Exception) -> Response:
    status = err.status_code if isinstance(err, HTTPException) else 500
    headers = {"Allow": allowed_methods(request)} if status == HTTP_405_METHOD_NOT_ALLOWED else None
    return error_response(status, STATUS_MESSAGES.get(status, "ошибка запроса"), headers=headers)


HANDLERS: tuple[tuple[type[Exception], Callable[[Request, Exception], Awaitable[Response]]], ...] = (
    (DomainError, domain_error),
    (AuthenticationError, authentication_error),
    (AccessDeniedError, access_denied),
    (BodyFormatError, body_format),
    (MediaTypeError, media_type),
    (UpstreamError, upstream_error),
    (RequestValidationError, validation_error),
    (HTTPException, http_error),
)


def register(app: FastAPI) -> None:
    for kind, handler in HANDLERS:
        app.add_exception_handler(kind, handler)
