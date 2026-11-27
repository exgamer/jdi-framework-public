"""Модель хранения тарифа (`billing.tariffs`)."""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from parking_service.infrastructure.postgres.base import Base

DEFAULT_TARIFF_UNIQUE_INDEX = "tariffs_partner_id_default_unique"


class TariffModel(Base):
    """Строка `billing.tariffs`: один тариф по умолчанию на партнёра — частичный уникальный индекс.

    Author: First Last <name@example.com>
    """

    __tablename__ = "tariffs"
    __table_args__ = (
        CheckConstraint("grace_minutes BETWEEN 0 AND 1440", name="grace_minutes"),
        CheckConstraint("price > 0", name="price"),
        Index("tariffs_partner_id_id_index", "partner_id", text("id DESC")),
        Index(DEFAULT_TARIFF_UNIQUE_INDEX, "partner_id", unique=True, postgresql_where=text("is_default")),
        {"schema": "billing"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # партнёр с тарифами не удаляется: тарифы нужны истории расчётов
    partner_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("identity.partners.id", onupdate="RESTRICT", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(255))
    currency: Mapped[str] = mapped_column(String(3))
    grace_minutes: Mapped[int] = mapped_column(Integer, server_default="0")
    price: Mapped[int] = mapped_column(BigInteger)
    is_default: Mapped[bool] = mapped_column(Boolean, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
