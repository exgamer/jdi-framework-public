"""Модели хранения администраторов (`identity.admins`, права, партнёры)."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from parking_service.infrastructure.postgres.base import Base


class AdminModel(Base):
    """Строка `identity.admins`; `system_roles` — JSON-массив строк, разбирает маппер.

    Author: First Last <name@example.com>
    """

    __tablename__ = "admins"
    __table_args__ = ({"schema": "identity"},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    system_roles: Mapped[object] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AdminPermissionModel(Base):
    __tablename__ = "admin_permissions"
    __table_args__ = ({"schema": "identity"},)

    admin_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("identity.admins.id", onupdate="RESTRICT", ondelete="CASCADE"), primary_key=True
    )
    permission: Mapped[str] = mapped_column(String(255), primary_key=True)


class AdminPartnerModel(Base):
    __tablename__ = "admin_partners"
    __table_args__ = ({"schema": "identity"},)

    admin_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("identity.admins.id", onupdate="RESTRICT", ondelete="CASCADE"), primary_key=True
    )
    partner_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("identity.partners.id", onupdate="RESTRICT", ondelete="CASCADE"), primary_key=True
    )
