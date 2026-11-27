import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import AsyncConnection

from tests.integration.conftest import ROOT

pytestmark = pytest.mark.integration


def down_and_up(connection: Connection) -> list[str]:
    config = Config(f"{ROOT}/alembic.ini")
    config.attributes["connection"] = connection
    command.downgrade(config, "base")
    left = [r[0] for r in connection.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'billing'"))]
    command.upgrade(config, "head")
    return left


async def test_every_migration_rolls_back_and_applies_again(connection: AsyncConnection) -> None:
    left = await connection.run_sync(down_and_up)

    assert left == []
    count = await connection.scalar(text("SELECT count(*) FROM billing.tariffs"))
    assert count == 0
