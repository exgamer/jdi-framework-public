"""Таблицы identity: партнёры, администраторы, их права и партнёры (в реальной системе — общая БД администраторов)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "2026_10_27_100000"
down_revision = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS identity")
    op.create_table(
        "partners",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema="identity",
    )
    op.create_table(
        "admins",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("system_roles", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema="identity",
    )
    op.create_table(
        "admin_permissions",
        sa.Column(
            "admin_id",
            sa.BigInteger,
            sa.ForeignKey("identity.admins.id", onupdate="RESTRICT", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("permission", sa.String(255), primary_key=True),
        schema="identity",
    )
    op.create_table(
        "admin_partners",
        sa.Column(
            "admin_id",
            sa.BigInteger,
            sa.ForeignKey("identity.admins.id", onupdate="RESTRICT", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "partner_id",
            sa.BigInteger,
            sa.ForeignKey("identity.partners.id", onupdate="RESTRICT", ondelete="CASCADE"),
            primary_key=True,
        ),
        schema="identity",
    )


def downgrade() -> None:
    op.drop_table("admin_partners", schema="identity")
    op.drop_table("admin_permissions", schema="identity")
    op.drop_table("admins", schema="identity")
    op.drop_table("partners", schema="identity")
    op.execute("DROP SCHEMA identity")
