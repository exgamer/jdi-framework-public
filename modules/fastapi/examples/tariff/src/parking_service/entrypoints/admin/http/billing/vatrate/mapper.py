"""Схемы HTTP ↔ данные сценариев ставки НДС."""

from parking_service.domains.billing.vatrate.dto import NewVatRate
from parking_service.domains.billing.vatrate.entity import VatRate
from parking_service.entrypoints.admin.http.billing.vatrate.schemas import VatRateCreate, VatRateRead


def to_new(body: VatRateCreate) -> NewVatRate:
    return NewVatRate(name=body.name, percent=body.percent)


def to_read(vat_rate: VatRate) -> VatRateRead:
    if vat_rate.id is None:
        raise ValueError("an unsaved record in a response")  # ошибка сборки сценария, не клиента
    return VatRateRead(id=vat_rate.id, name=vat_rate.name, percent=vat_rate.percent)
