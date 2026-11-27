"""Инварианты значений тарифа — чистые функции: ошибка на каждое поле сразу, `FieldsError` (422)."""

from parking_service.common.errors import FieldsError
from parking_service.common.unset import UNSET
from parking_service.domains.billing.tariff.dto import Patch
from parking_service.domains.billing.tariff.entity import Tariff

MAX_GRACE_MINUTES = 1440
GRACE_MINUTES_MESSAGE = f"доп. время — от 0 до {MAX_GRACE_MINUTES} минут"


def validate_tariff(tariff: Tariff) -> None:
    fields: dict[str, str] = {}
    if not tariff.name.strip():
        fields["name"] = "название обязательно"
    if tariff.price <= 0:
        fields["price"] = "цена должна быть больше нуля"
    if not 0 <= tariff.grace_minutes <= MAX_GRACE_MINUTES:
        fields["grace_minutes"] = GRACE_MINUTES_MESSAGE
    if fields:
        raise FieldsError(fields)


def validate_patch(patch: Patch) -> None:
    fields: dict[str, str] = {}
    if patch.name is not UNSET and not patch.name.strip():
        fields["name"] = "название не может быть пустым"
    if patch.grace_minutes is not UNSET and not 0 <= patch.grace_minutes <= MAX_GRACE_MINUTES:
        fields["grace_minutes"] = GRACE_MINUTES_MESSAGE
    if fields:
        raise FieldsError(fields)
