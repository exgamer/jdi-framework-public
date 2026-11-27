"""Запуск миграций Alembic: БД — `DATABASE_URL` из окружения (драйвер asyncpg), метаданные — все модели (`registry.py`);
каждая миграция с её отметкой — в своей транзакции."""

import asyncio

from alembic import context
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from parking_service.bootstrap.settings import load_migration_settings
from parking_service.infrastructure.postgres.registry import metadata


def run(connection: Connection) -> None:
    context.configure(
        connection=connection, target_metadata=metadata(), include_schemas=True, transaction_per_migration=True
    )
    with context.begin_transaction():
        context.run_migrations()


async def main() -> None:
    engine = create_async_engine(load_migration_settings().database_url.get_secret_value())
    try:
        async with engine.connect() as connection:
            await connection.run_sync(run)
            await connection.commit()
    finally:
        await engine.dispose()


given = context.config.attributes.get("connection")  # интеграционные тесты передают своё соединение
if isinstance(given, Connection):
    run(given)
else:
    asyncio.run(main())
