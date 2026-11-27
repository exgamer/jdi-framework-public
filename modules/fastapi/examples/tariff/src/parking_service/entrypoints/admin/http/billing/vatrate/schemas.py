"""Схемы тела и ответа маршрутов ставки НДС."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from parking_service.domains.billing.vatrate.validator import MAX_PERCENT


class VatRateCreate(BaseModel):
    """Тело создания ставки: неизвестное поле — 422.

    Author: First Last <name@example.com>
    """

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(min_length=1, max_length=255)]
    percent: Annotated[int, Field(strict=True, ge=0, le=MAX_PERCENT)]


class VatRateRead(BaseModel):
    id: int
    name: str
    percent: int
