"""Общая цепочка HTTP — чистые ASGI-middleware: идентификатор запроса, `nosniff`, журнал и метрики запроса; лимит тела."""

import time

import structlog
from prometheus_client import CollectorRegistry, Counter, Histogram
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from parking_service.entrypoints.http import request_id
from parking_service.entrypoints.http.responses import INTERNAL_MESSAGE, error_response

BODY_LIMIT = 1 << 20
BODY_METHODS = frozenset({"POST", "PUT", "PATCH"})


class HttpMetrics:
    """Счётчик и длительность запросов: метки — метод, шаблон маршрута, код; без неограниченных меток (id, query).

    Author: First Last <name@example.com>
    """

    def __init__(self, registry: CollectorRegistry) -> None:
        self.requests = Counter(
            "http_requests_total", "HTTP requests", ["method", "route", "status"], registry=registry
        )
        self.duration = Histogram(
            "http_request_duration_seconds", "HTTP request duration", ["method", "route"], registry=registry
        )


def route_of(scope: Scope) -> str:
    """Шаблон маршрута (`/admin/v1/tariffs/{tariff_id}`); не сопоставлен — `unmatched`: путь не становится меткой."""
    route = scope.get("route")
    path = getattr(route, "path", None)
    return path if isinstance(path, str) else "unmatched"


class RequestContextMiddleware:
    """Внешнее звено: `X-Request-ID` (в контекст лога и в ответ), `X-Content-Type-Options: nosniff`, запись журнала и
    метрики по шаблону маршрута; непойманная ошибка — 500 в формате API с тем же `X-Request-ID`."""

    def __init__(self, app: ASGIApp, metrics: HttpMetrics) -> None:
        self.app = app
        self.metrics = metrics
        self.log = structlog.get_logger("http")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = dict(scope["headers"]).get(request_id.HEADER.lower().encode())
        rid = request_id.accept_or_create(incoming.decode("latin-1") if incoming else None)
        request_id.bind(rid)
        structlog.contextvars.bind_contextvars(request_id=rid)
        status, started_response = 500, False
        started = time.perf_counter()

        async def send_with_headers(message: Message) -> None:
            nonlocal status, started_response
            if message["type"] == "http.response.start":
                status, started_response = message["status"], True
                headers = list(message.get("headers", []))
                headers += [(request_id.HEADER.encode(), rid.encode()), (b"x-content-type-options", b"nosniff")]
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception:  # граница входа: непойманная ошибка — 500 в формате API и запись с трассой
            self.log.exception("unhandled error", error_report=True)
            if not started_response:
                await error_response(500, INTERNAL_MESSAGE)(scope, receive, send_with_headers)
        finally:
            elapsed = time.perf_counter() - started
            route = route_of(scope)
            self.metrics.requests.labels(scope["method"], route, str(status)).inc()
            self.metrics.duration.labels(scope["method"], route).observe(elapsed)
            self.log.info("request", method=scope["method"], route=route, status=status, ms=round(elapsed * 1000, 1))
            structlog.contextvars.clear_contextvars()


class BodyLimitMiddleware:
    """Тело больше `BODY_LIMIT` — 413 до разбора: читается не больше лимита, принятое тело отдаётся приложению заново."""

    def __init__(self, app: ASGIApp, limit: int = BODY_LIMIT) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in BODY_METHODS:
            await self.app(scope, receive, send)
            return
        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > self.limit:
            await self._too_large(scope, receive, send)
            return
        chunks: list[bytes] = []
        size, more = 0, True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > self.limit:
                await self._too_large(scope, receive, send)
                return
            chunks.append(chunk)
            more = message.get("more_body", False)
        body = b"".join(chunks)
        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)

    async def _too_large(self, scope: Scope, receive: Receive, send: Send) -> None:
        await error_response(413, "тело запроса больше 1 МБ")(scope, receive, send)
