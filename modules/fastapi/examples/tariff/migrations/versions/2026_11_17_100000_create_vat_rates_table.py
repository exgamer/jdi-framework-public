"""Справочник ставок НДС `billing.vat_rates`."""

import sqlalchemy as sa
from alembic import op

revision = "2026_11_17_100000"
down_revision = "2026_10_27_100100"


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS billing")
    op.create_table(
        "vat_rates",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        # ставка в целых процентах
        sa.Column("percent", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("percent BETWEEN 0 AND 100", name="percent"),
        schema="billing",
    )


def downgrade() -> None:
    op.drop_table("vat_rates", schema="billing")
