"""Модель хранения партнёра → сущность домена."""

from parking_service.common.currency import Currency
from parking_service.domains.identity.partner.entity import Partner
from parking_service.infrastructure.postgres.identity.partner.models import PartnerModel


def model_to_entity(model: PartnerModel) -> Partner:
    return Partner(id=model.id, is_active=model.is_active, currency=Currency(model.currency))
