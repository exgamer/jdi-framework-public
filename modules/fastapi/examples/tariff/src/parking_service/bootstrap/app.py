"""Сборка приложения: настройки → журнал → ресурсы в lifespan → маршруты, таблица ошибок, общая цепочка.
Запуск — `uvicorn parking_service.bootstrap.app:create_app --factory`; миграции — отдельно (`alembic upgrade head`)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from prometheus_client import CollectorRegistry

from parking_service.bootstrap import errors, logging
from parking_service.bootstrap.container import Container
from parking_service.bootstrap.settings import Settings, SettingsError, load_settings
from parking_service.entrypoints.admin.http.router import router as admin_router
from parking_service.entrypoints.http.middleware import BodyLimitMiddleware, HttpMetrics, RequestContextMiddleware
from parking_service.entrypoints.system.http.health.router import router as health_router
from parking_service.entrypoints.system.http.metrics.router import router as metrics_router

OPENAPI_URL = "/swagger/doc.json"


def build(settings: Settings) -> FastAPI:
    """Приложение; ресурсы создаёт lifespan (тесты без lifespan подменяют заглушки зависимостей сами)."""
    registry = CollectorRegistry()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        container = Container.create(settings, registry)
        app.dependency_overrides.update(container.providers())
        structlog.get_logger("app").info("started", swagger=settings.swagger_enabled)
        try:
            yield
        finally:
            await container.close()

    app = FastAPI(
        title="parking-service",
        lifespan=lifespan,
        openapi_url=OPENAPI_URL if settings.swagger_enabled else None,
        docs_url=None,
        redoc_url=None,
    )
    app.include_router(admin_router)
    app.include_router(health_router)
    app.include_router(metrics_router)
    errors.register(app)
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(RequestContextMiddleware, metrics=HttpMetrics(registry))
    return app


def create_app() -> FastAPI:
    """Фабрика для uvicorn; настройка не прошла проверку — все проблемы в лог и код 1."""
    try:
        settings = load_settings()
    except SettingsError as err:
        logging.configure("info")
        structlog.get_logger("app").error("start failed", error=str(err))
        raise SystemExit(1) from err
    logging.configure(settings.log_level)
    return build(settings)
