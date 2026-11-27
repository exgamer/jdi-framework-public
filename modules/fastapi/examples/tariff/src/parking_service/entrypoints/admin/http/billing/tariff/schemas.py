"""Схемы тела и ответа маршрутов тарифа: отдельные для создания, обновления и чтения; границы на каждом поле."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from parking_service.common.currency import Currency
from parking_service.domains.billing.tariff.validator import MAX_GRACE_MINUTES
from parking_service.entrypoints.http.path import MAX_ID

MAX_NAME_LENGTH = 255
MAX_PRICE = 100_000_000

PartnerId = Annotated[int, Field(strict=True, gt=0, le=MAX_ID)]
Name = Annotated[str, Field(min_length=1, max_length=MAX_NAME_LENGTH)]
GraceMinutes = Annotated[int, Field(strict=True, ge=0, le=MAX_GRACE_MINUTES)]


class TariffCreate(BaseModel):
    """Тело создания: неизвестное поле — 422; числа — только числами JSON (строка «5» — 422).

    Author: First Last <name@example.com>
    """

    model_config = ConfigDict(extra="forbid")

    partner_id: PartnerId
    name: Name
    currency: Currency
    grace_minutes: GraceMinutes = 0
    price: Annotated[int, Field(strict=True, gt=0, le=MAX_PRICE)]


class TariffUpdate(BaseModel):
    """Частичное обновление: не присланное поле не меняется (`model_fields_set`), `null` — 422 (поля не обнуляются)."""

    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    grace_minutes: GraceMinutes | None = None

    @field_validator("name", "grace_minutes", mode="before")
    @classmethod
    def not_null(cls, value: object) -> object:
        """Проверка только присланного значения: умолчание не проверяется."""
        if value is None:
            raise ValueError("null не допускается")
        return value


class TariffRead(BaseModel):
    id: int
    partner_id: int
    name: str
    currency: Currency
    grace_minutes: int
    price: int
    is_default: bool
    is_active: bool
