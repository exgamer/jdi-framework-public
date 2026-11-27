"""Ошибки домена ставки НДС."""

from parking_service.common.errors import NotFoundError


class VatRateNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("ставка НДС не найдена")
