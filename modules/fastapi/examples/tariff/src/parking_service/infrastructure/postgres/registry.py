"""Все модели хранения — метаданные для автогенерации миграций (`migrations/env.py`): модель нового модуля — строка
здесь."""

from sqlalchemy import MetaData

from parking_service.infrastructure.postgres.base import Base
from parking_service.infrastructure.postgres.billing.tariff.models import TariffModel
from parking_service.infrastructure.postgres.billing.vatrate.models import VatRateModel
from parking_service.infrastructure.postgres.identity.admin.models import AdminModel
from parking_service.infrastructure.postgres.identity.partner.models import PartnerModel

MODELS = (
    AdminModel,
    PartnerModel,
    TariffModel,
    VatRateModel,
)


def metadata() -> MetaData:
    """Метаданные базы после импорта всех моделей `MODELS`."""
    return Base.metadata
