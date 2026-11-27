"""Модель хранения партнёра (`identity.partners`)."""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from parking_service.infrastructure.postgres.base import Base


class PartnerModel(Base):
    """Строка `identity.partners`.

    Author: First Last <name@example.com>
    """

    __tablename__ = "partners"
    __table_args__ = ({"schema": "identity"},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    currency: Mapped[str] = mapped_column(String(3))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
