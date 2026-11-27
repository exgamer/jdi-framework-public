"""Схемы HTTP ↔ данные сценариев тарифа: поля — явно, без `**model_dump()`."""

from parking_service.common.unset import UNSET
from parking_service.domains.billing.tariff.dto import Paginated, PartnerScope, Patch, Search
from parking_service.domains.billing.tariff.entity import Tariff
from parking_service.entrypoints.admin.http.billing.tariff.schemas import TariffCreate, TariffRead, TariffUpdate
from parking_service.entrypoints.http.pagination import Page
from parking_service.entrypoints.http.responses import ListMeta, ListResponse
from parking_service.workflows.create_tariff_workflow import CreateTariffParams


def to_search(scope: PartnerScope, page: Page, partner_id: int | None) -> Search:
    return Search(scope=scope, page=page.page, per_page=page.per_page, partner_id=partner_id)


def to_params(body: TariffCreate) -> CreateTariffParams:
    return CreateTariffParams(
        partner_id=body.partner_id,
        name=body.name,
        currency=body.currency,
        grace_minutes=body.grace_minutes,
        price=body.price,
    )


def to_patch(body: TariffUpdate) -> Patch:
    """Только присланные поля; `None` присланным быть не может — его отклонила схема."""
    sent = body.model_fields_set
    return Patch(
        name=body.name if "name" in sent and body.name is not None else UNSET,
        grace_minutes=body.grace_minutes if "grace_minutes" in sent and body.grace_minutes is not None else UNSET,
    )


def to_read(tariff: Tariff) -> TariffRead:
    if tariff.id is None:
        raise ValueError("an unsaved tariff in a response")  # ошибка сборки сценария, не клиента
    return TariffRead(
        id=tariff.id,
        partner_id=tariff.partner_id,
        name=tariff.name,
        currency=tariff.currency,
        grace_minutes=tariff.grace_minutes,
        price=tariff.price,
        is_default=tariff.is_default,
        is_active=tariff.is_active,
    )


def to_list(paginated: Paginated, page: Page) -> ListResponse[TariffRead]:
    return ListResponse(
        data=[to_read(t) for t in paginated.items],
        meta=ListMeta(page=page.page, per_page=page.per_page, total=paginated.total),
    )
