"""Инварианты значений ставки НДС — ошибка на каждое поле сразу."""

from parking_service.common.errors import FieldsError
from parking_service.domains.billing.vatrate.dto import NewVatRate

MAX_PERCENT = 100


def validate_new(params: NewVatRate) -> None:
    fields: dict[str, str] = {}
    if not params.name.strip():
        fields["name"] = "название обязательно"
    if not 0 <= params.percent <= MAX_PERCENT:
        fields["percent"] = f"ставка — от 0 до {MAX_PERCENT} %"
    if fields:
        raise FieldsError(fields)
