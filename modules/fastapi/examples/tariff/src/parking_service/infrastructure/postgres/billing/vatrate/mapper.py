"""Модель хранения ставки НДС → сущность домена."""

from parking_service.domains.billing.vatrate.entity import VatRate
from parking_service.infrastructure.postgres.billing.vatrate.models import VatRateModel


def model_to_entity(model: VatRateModel) -> VatRate:
    return VatRate(id=model.id, name=model.name, percent=model.percent)
