"""Проверки живости и готовности: без аутентификации, закрыты снаружи на ingress."""

import asyncio
from importlib.metadata import version
from typing import Annotated, Protocol

import structlog
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from parking_service.entrypoints.http.responses import DataResponse, error_response
from parking_service.entrypoints.http.wiring import not_wired

READY_TIMEOUT_SECONDS = 2.0

router = APIRouter(prefix="/health", tags=["system"])
log = structlog.get_logger("health")


class ReadinessProbe(Protocol):
    async def check(self) -> None:
        """Зависимость отвечает; нет — исключение."""
        ...


def readiness_probe() -> ReadinessProbe:
    not_wired("readiness_probe")


class HealthRead(BaseModel):
    status: str
    version: str


def health(status: str) -> DataResponse[HealthRead]:
    return DataResponse(data=HealthRead(status=status, version=version("parking-service")))


@router.get("/live")
async def live() -> DataResponse[HealthRead]:
    """Процесс жив — без зависимостей."""
    return health("ok")


@router.get("/ready", response_model=None)
async def ready(probe: Annotated[ReadinessProbe, Depends(readiness_probe)]) -> DataResponse[HealthRead] | JSONResponse:
    """БД отвечает за таймаут; нет — 503 без причины в ответе, причина — предупреждение в лог."""
    try:
        async with asyncio.timeout(READY_TIMEOUT_SECONDS):
            await probe.check()
    except Exception as err:  # noqa: BLE001 — граница проверки: любая ошибка зависимости — «не готов», причина в лог
        log.warning("not ready", error=f"{type(err).__name__}: {err}")
        return error_response(503, "сервис не готов")
    return health("ok")
