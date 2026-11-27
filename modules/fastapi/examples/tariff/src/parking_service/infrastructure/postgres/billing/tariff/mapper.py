"""Модель хранения тарифа → сущность домена."""

from parking_service.common.currency import Currency
from parking_service.domains.billing.tariff.dto import TariffState
from parking_service.domains.billing.tariff.entity import Tariff
from parking_service.infrastructure.postgres.billing.tariff.models import TariffModel


def model_to_entity(model: TariffModel) -> Tariff:
    return Tariff.restore(
        id=model.id,
        partner_id=model.partner_id,
        name=model.name,
        currency=Currency(model.currency),
        grace_minutes=model.grace_minutes,
        price=model.price,
        state=TariffState(is_default=model.is_default, is_active=model.is_active),
    )
