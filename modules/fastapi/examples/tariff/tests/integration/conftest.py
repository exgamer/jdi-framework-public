"""Postgres для интеграционных тестов: `TEST_DATABASE_URL` (отдельная пустая БД со словом test в имени) или контейнер
Testcontainers; нет ни того, ни Docker — тесты пропускаются с причиной. Миграции — один раз на сессию (это и проверка
миграций), каждый тест — в транзакции, которая откатывается (сессия пишет в точках сохранения)."""

import os
from collections.abc import AsyncIterator, Iterator

import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import Connection, make_url
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, create_async_engine

from parking_service.bootstrap.settings import async_driver_url

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
POSTGRES_IMAGE = "postgres:18-alpine"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Каждый тест этой папки — интеграционный: обычный прогон (`-m "not integration"`) его не берёт."""
    here = os.path.dirname(os.path.abspath(__file__))
    for item in items:
        if str(item.path).startswith(here):
            item.add_marker(pytest.mark.integration)


def guarded(url: str) -> str:
    """Только БД со словом test в имени: тесты не трогают общую БД разработки."""
    name = make_url(url).database or ""
    if "test" not in name:
        pytest.fail(f"TEST_DATABASE_URL: database {name!r} has no «test» in its name — refused before any query")
    return url


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    given = os.environ.get("TEST_DATABASE_URL")
    if given:
        yield guarded(async_driver_url(SecretStr(given)).get_secret_value())
        return
    try:
        from testcontainers.community.postgres import PostgresContainer  # noqa: PLC0415 — нужен только без TEST_DATABASE_URL
    except ImportError:
        pytest.skip("TEST_DATABASE_URL is not set and testcontainers is not installed")
    container = PostgresContainer(POSTGRES_IMAGE, dbname="tariff_test", driver="asyncpg")
    try:
        container.start()
    except Exception as err:  # noqa: BLE001 — нет Docker любого вида — пропуск с причиной, не падение
        pytest.skip(f"TEST_DATABASE_URL is not set and Docker is unavailable: {type(err).__name__}")
    try:
        yield container.get_connection_url()
    finally:
        container.stop()


def upgrade(connection: Connection) -> None:
    config = Config(os.path.join(ROOT, "alembic.ini"))
    config.attributes["connection"] = connection
    command.upgrade(config, "head")


@pytest.fixture(scope="session")
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(database_url)
    async with engine.begin() as connection:
        await connection.run_sync(upgrade)
    yield engine
    await engine.dispose()


@pytest.fixture
async def connection(engine: AsyncEngine) -> AsyncIterator[AsyncConnection]:
    async with engine.connect() as connection:
        transaction = await connection.begin()
        yield connection
        await transaction.rollback()


@pytest.fixture
async def session(connection: AsyncConnection) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(connection, expire_on_commit=False, join_transaction_mode="create_savepoint") as session:
        yield session
