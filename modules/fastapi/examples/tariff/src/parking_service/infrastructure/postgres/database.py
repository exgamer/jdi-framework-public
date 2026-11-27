"""Пул соединений Postgres с таймаутами и проверка готовности."""

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine


@dataclass(frozen=True, slots=True)
class DatabaseSettings:
    """Пул и таймауты: запрос — `statement_timeout` на сервере, ожидание соединения из пула — `pool_timeout`.

    Author: First Last <name@example.com>
    """

    url: str
    pool_size: int
    max_overflow: int
    pool_timeout_seconds: float
    pool_recycle_seconds: int
    connect_timeout_seconds: float
    statement_timeout_ms: int


def create_engine(settings: DatabaseSettings) -> AsyncEngine:
    return create_async_engine(
        settings.url,
        pool_size=settings.pool_size,
        max_overflow=settings.max_overflow,
        pool_timeout=settings.pool_timeout_seconds,
        pool_recycle=settings.pool_recycle_seconds,
        pool_pre_ping=True,
        connect_args={
            "timeout": settings.connect_timeout_seconds,
            "server_settings": {"statement_timeout": str(settings.statement_timeout_ms)},
        },
    )


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """`expire_on_commit=False`: после фиксации атрибуты не перечитываются неявным запросом (в async — ошибка)."""
    return async_sessionmaker(engine, expire_on_commit=False)


class DatabaseReadiness:
    """Готовность БД: `SELECT 1` с таймаутом; ошибка — исключение драйвера, причину пишет вызывающий."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def check(self) -> None:
        async with self._engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
