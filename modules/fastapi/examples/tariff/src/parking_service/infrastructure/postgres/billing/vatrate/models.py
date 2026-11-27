"""Модель хранения ставки НДС (`billing.vat_rates`)."""

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from parking_service.infrastructure.postgres.base import Base


class VatRateModel(Base):
    """Строка `billing.vat_rates`.

    Author: First Last <name@example.com>
    """

    __tablename__ = "vat_rates"
    __table_args__ = (CheckConstraint("percent BETWEEN 0 AND 100", name="percent"), {"schema": "billing"})

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    percent: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
