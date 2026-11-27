"""Тарифы партнёров `billing.tariffs`."""

import sqlalchemy as sa
from alembic import op

revision = "2026_10_27_100100"
down_revision = "2026_10_27_100000"


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS billing")
    op.create_table(
        "tariffs",
        sa.Column("id", sa.BigInteger, primary_key=True),
        # партнёр с тарифами не удаляется: тарифы нужны истории расчётов
        sa.Column(
            "partner_id",
            sa.BigInteger,
            sa.ForeignKey("identity.partners.id", onupdate="RESTRICT", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("grace_minutes", sa.Integer, nullable=False, server_default="0"),
        sa.Column("price", sa.BigInteger, nullable=False),
        sa.Column("is_default", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("grace_minutes BETWEEN 0 AND 1440", name="grace_minutes"),
        sa.CheckConstraint("price > 0", name="price"),
        schema="billing",
    )
    # список тарифов партнёра, новые первыми
    op.create_index("tariffs_partner_id_id_index", "tariffs", ["partner_id", sa.text("id DESC")], schema="billing")
    # один тариф по умолчанию на партнёра: защита от параллельной смены
    op.create_index(
        "tariffs_partner_id_default_unique",
        "tariffs",
        ["partner_id"],
        unique=True,
        schema="billing",
        postgresql_where=sa.text("is_default"),
    )


def downgrade() -> None:
    op.drop_table("tariffs", schema="billing")
    op.execute("DROP SCHEMA billing")
