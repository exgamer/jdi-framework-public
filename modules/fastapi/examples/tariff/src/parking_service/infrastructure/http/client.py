"""Вызов внешнего HTTP-сервиса: общий клиент на сервис (создаёт корень композиции, таймаут — на клиенте), ошибки —
типизированные: ответ с ошибкой или мусор — 502, недоступен — 503, таймаут — 504."""

import httpx
from pydantic import BaseModel, ValidationError

REQUEST_ID_HEADER = "X-Request-ID"
MAX_RESPONSE_BYTES = 1 << 20


class UpstreamError(Exception):
    """Внешний сервис не дал ответа: вид — подкласс, подробности — текст для лога, не для клиента.

    Author: First Last <name@example.com>
    """


class UpstreamFailedError(UpstreamError):
    """Сервис ответил ошибкой или неразборчивым телом."""


class UpstreamUnavailableError(UpstreamError):
    """Соединение не установлено."""


class UpstreamTimeoutError(UpstreamError):
    """Сервис не ответил за таймаут клиента."""


class UpstreamStatusError(UpstreamFailedError):
    """Ответ с кодом не 2xx: код — для решения вызывающего (404 — «нет записи»)."""

    def __init__(self, status: int, path: str) -> None:
        super().__init__(f"{path}: status {status}")
        self.status = status


def new_client(base_url: str, timeout_seconds: float) -> httpx.AsyncClient:
    """Клиент сервиса на процесс: таймауты подключения, чтения, записи и пула; редиректы не следуются."""
    return httpx.AsyncClient(
        base_url=base_url,
        timeout=httpx.Timeout(timeout_seconds),
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=5),
        follow_redirects=False,
    )


async def get_json[T: BaseModel](client: httpx.AsyncClient, path: str, model: type[T], request_id: str | None) -> T:
    """GET и разбор тела в модель; код не 2xx — `UpstreamStatusError`."""
    headers = {REQUEST_ID_HEADER: request_id} if request_id else {}
    try:
        response = await client.get(path, headers=headers)
    except httpx.TimeoutException as err:
        raise UpstreamTimeoutError(f"{path}: timeout") from err
    except httpx.TransportError as err:
        raise UpstreamUnavailableError(f"{path}: {type(err).__name__}") from err
    if not response.is_success:
        raise UpstreamStatusError(response.status_code, path)
    if len(response.content) > MAX_RESPONSE_BYTES:
        raise UpstreamFailedError(f"{path}: response over {MAX_RESPONSE_BYTES} bytes")
    try:
        return model.model_validate_json(response.content)
    except ValidationError as err:
        raise UpstreamFailedError(f"{path}: unexpected body") from err
