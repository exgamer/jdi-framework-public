"""Корень композиции: ресурсы процесса (пул БД, HTTP-клиент реестра, ключ JWT, реестр метрик) и подмена заглушек
зависимостей края HTTP; без DI-контейнера."""

from collections.abc import AsyncIterator, Callable

import httpx
from prometheus_client import CollectorRegistry
from sqlalchemy.ext.asyncio import AsyncEngine

from parking_service.bootstrap.settings import Settings
from parking_service.domains.identity.admin.dto import AuthSettings
from parking_service.entrypoints.admin.http.auth import dependencies as auth
from parking_service.entrypoints.admin.http.billing.tariff import dependencies as tariff
from parking_service.entrypoints.http import wiring
from parking_service.entrypoints.http.request_id import current_request_id
from parking_service.entrypoints.system.http.health import router as health
from parking_service.entrypoints.system.http.metrics import router as metrics
from parking_service.infrastructure.http.cityparking.pricelimits.repository import CityParkingPriceLimitRepository
from parking_service.infrastructure.http.client import new_client
from parking_service.infrastructure.jwt.identity.admin.verifier import JwtTokenVerifier, load_public_key
from parking_service.infrastructure.postgres.database import (
    DatabaseReadiness,
    DatabaseSettings,
    create_engine,
    create_sessionmaker,
)
from parking_service.infrastructure.postgres.uow import SqlAlchemyUnitOfWork


class Container:
    """Ресурсы на процесс: создаются при старте (lifespan), закрываются при остановке; на запрос — единица работы, короткие единицы — по фабрике.

    Author: First Last <name@example.com>
    """

    def __init__(
        self, settings: Settings, engine: AsyncEngine, cityparking: httpx.AsyncClient, registry: CollectorRegistry
    ) -> None:
        self.settings = settings
        self.engine = engine
        self.sessions = create_sessionmaker(engine)
        self.cityparking = cityparking
        self.verifier = JwtTokenVerifier(load_public_key(settings.jwt_public_key_base64), settings.jwt_leeway_seconds)
        self.auth_settings = AuthSettings(guard_name=settings.jwt_guard_name)
        self.registry = registry
        self.readiness = DatabaseReadiness(engine)

    @classmethod
    def create(cls, settings: Settings, registry: CollectorRegistry) -> Container:
        engine = create_engine(
            DatabaseSettings(
                url=settings.database_url.get_secret_value(),
                pool_size=settings.database_pool_size,
                max_overflow=settings.database_max_overflow,
                pool_timeout_seconds=settings.database_pool_timeout_seconds,
                pool_recycle_seconds=settings.database_pool_recycle_seconds,
                connect_timeout_seconds=settings.database_connect_timeout_seconds,
                statement_timeout_ms=settings.database_statement_timeout_ms,
            )
        )
        client = new_client(str(settings.cityparking_base_url), settings.cityparking_timeout_seconds)
        return cls(settings, engine, client, registry)

    async def close(self) -> None:
        await self.cityparking.aclose()
        await self.engine.dispose()

    def new_unit_of_work(self) -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(self.sessions)

    async def unit_of_work(self) -> AsyncIterator[SqlAlchemyUnitOfWork]:
        async with self.new_unit_of_work() as uow:
            yield uow

    def price_limits(self) -> CityParkingPriceLimitRepository:
        return CityParkingPriceLimitRepository(self.cityparking, current_request_id)

    def providers(self) -> dict[Callable[..., object], Callable[..., object]]:
        """Заглушки края HTTP → провайдеры корня (`app.dependency_overrides`)."""
        return {
            wiring.unit_of_work: self.unit_of_work,
            wiring.unit_of_work_factory: lambda: self.new_unit_of_work,
            auth.token_verifier: lambda: self.verifier,
            auth.auth_settings: lambda: self.auth_settings,
            tariff.price_limit_repository: self.price_limits,
            health.readiness_probe: lambda: self.readiness,
            metrics.metrics_registry: lambda: self.registry,
        }
