"""Формат ответа: запись — `{"data": …}`, список — `{"data": […], "meta": {…}}`, ошибка —
`{"error": {"code", "message", "fields"}}` (`fields` — только для 422)."""

from collections.abc import Mapping, Sequence

from fastapi.responses import JSONResponse
from pydantic import BaseModel

CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "validation_failed",
    502: "bad_gateway",
    503: "service_unavailable",
    504: "gateway_timeout",
}
INTERNAL_MESSAGE = "внутренняя ошибка сервера"


class DataResponse[T](BaseModel):
    data: T


class ListMeta(BaseModel):
    page: int
    per_page: int
    total: int


class ListResponse[T](BaseModel):
    data: Sequence[T]
    meta: ListMeta


class ErrorData(BaseModel):
    code: str
    message: str
    fields: dict[str, str] | None = None


class ErrorResponse(BaseModel):
    """Тело ошибки для схемы API (`responses=` маршрутов)."""

    error: ErrorData


def error_response(
    status: int, message: str, fields: Mapping[str, str] | None = None, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    error = ErrorData(
        code=CODES.get(status, "internal_error"), message=message, fields=dict(fields) if fields else None
    )
    return JSONResponse(
        ErrorResponse(error=error).model_dump(exclude_none=True), status_code=status, headers=dict(headers or {})
    )


def documented(*statuses: int) -> dict[int | str, dict[str, object]]:
    """Ответы-ошибки маршрута для схемы API."""
    return {status: {"model": ErrorResponse} for status in statuses}
