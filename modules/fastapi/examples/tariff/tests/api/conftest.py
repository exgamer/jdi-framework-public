"""Приложение без lifespan: заглушки зависимостей подменены фейками в памяти, JWT — настоящий верификатор с тестовым
ключом; запросы — httpx через ASGITransport."""

from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from prometheus_client import CollectorRegistry
from pydantic import HttpUrl, SecretStr

from parking_service.bootstrap.app import build
from parking_service.bootstrap.settings import Settings
from parking_service.common.currency import Currency
from parking_service.domains.identity.admin.dto import AuthSettings
from parking_service.domains.identity.admin.entity import Admin
from parking_service.domains.identity.admin.enums import SystemRole
from parking_service.domains.identity.partner.entity import Partner
from parking_service.entrypoints.admin.http.auth import dependencies as auth
from parking_service.entrypoints.admin.http.billing.tariff import dependencies as tariff
from parking_service.entrypoints.http import wiring
from parking_service.entrypoints.system.http.health import router as health
from parking_service.entrypoints.system.http.metrics import router as metrics
from parking_service.infrastructure.jwt.identity.admin.verifier import JwtTokenVerifier, load_public_key
from tests.fakes import FakePriceLimitRepository, FakeUnitOfWork
from tests.support import GUARD, Keys, new_keys, token

SUPER_ADMIN, PARTNER_ADMIN, VIEWER = 1, 2, 3
ALL_PERMISSIONS = frozenset(
    {"parking.admin.tariffs.view", "parking.admin.tariffs.create", "parking.admin.tariffs.update"}
)


class Probe:
    def __init__(self) -> None:
        self.error: Exception | None = None

    async def check(self) -> None:
        if self.error:
            raise self.error


@pytest.fixture(scope="session")
def keys() -> Keys:
    return new_keys()


@pytest.fixture
def uow() -> FakeUnitOfWork:
    uow = FakeUnitOfWork()
    uow.admins.rows[SUPER_ADMIN] = Admin(id=SUPER_ADMIN, system_roles=frozenset({SystemRole.SUPER_ADMIN}))
    uow.admins.rows[PARTNER_ADMIN] = Admin(
        id=PARTNER_ADMIN, permissions=ALL_PERMISSIONS, allowed_partner_ids=frozenset({10})
    )
    uow.admins.rows[VIEWER] = Admin(
        id=VIEWER, permissions=frozenset({"parking.admin.tariffs.view"}), allowed_partner_ids=frozenset({10})
    )
    uow.partners.rows[10] = Partner(id=10, is_active=True, currency=Currency.KZT)
    uow.partners.rows[20] = Partner(id=20, is_active=True, currency=Currency.KZT)
    return uow


@pytest.fixture
def limits() -> FakePriceLimitRepository:
    return FakePriceLimitRepository()


@pytest.fixture
def probe() -> Probe:
    return Probe()


@pytest.fixture
def app(keys: Keys, uow: FakeUnitOfWork, limits: FakePriceLimitRepository, probe: Probe) -> FastAPI:
    settings = Settings(
        database_url=SecretStr("postgresql+asyncpg://test@localhost/unused"),
        jwt_public_key_base64=keys.public_base64,
        jwt_guard_name=GUARD,
        cityparking_base_url=HttpUrl("http://registry"),
        swagger_enabled=True,
    )
    app = build(settings)

    async def fake_uow() -> AsyncIterator[FakeUnitOfWork]:
        async with uow:
            yield uow

    overrides: dict[Callable[..., Any], Callable[..., Any]] = {
        wiring.unit_of_work: fake_uow,
        wiring.unit_of_work_factory: lambda: lambda: uow,
        auth.token_verifier: lambda: JwtTokenVerifier(load_public_key(keys.public_base64), 0),
        auth.auth_settings: lambda: AuthSettings(guard_name=GUARD),
        tariff.price_limit_repository: lambda: limits,
        health.readiness_probe: lambda: probe,
        metrics.metrics_registry: CollectorRegistry,
    }
    app.dependency_overrides.update(overrides)
    return app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client


@pytest.fixture
def as_admin(keys: Keys) -> Callable[[int], dict[str, str]]:
    def headers(admin_id: int) -> dict[str, str]:
        return {"Authorization": f"Bearer {token(keys, sub=str(admin_id))}"}

    return headers
