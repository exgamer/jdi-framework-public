"""Права администратора на маршрутах — имена прав сервиса авторизации."""

from enum import StrEnum


class AdminPermission(StrEnum):
    """Право на маршруте: каждый маршрут админки объявляет своё (`require(...)`).

    Author: First Last <name@example.com>
    """

    TARIFFS_VIEW = "parking.admin.tariffs.view"
    TARIFFS_CREATE = "parking.admin.tariffs.create"
    TARIFFS_UPDATE = "parking.admin.tariffs.update"
    VAT_RATES_VIEW = "parking.admin.vat-rates.view"
    VAT_RATES_CREATE = "parking.admin.vat-rates.create"
