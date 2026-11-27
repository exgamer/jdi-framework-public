"""Метрики Prometheus `/metrics`: без аутентификации, закрыты снаружи на ingress."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, generate_latest

from parking_service.entrypoints.http.wiring import not_wired

router = APIRouter(tags=["system"])


def metrics_registry() -> CollectorRegistry:
    not_wired("metrics_registry")


@router.get("/metrics", include_in_schema=False)
async def metrics(registry: Annotated[CollectorRegistry, Depends(metrics_registry)]) -> Response:
    return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)
