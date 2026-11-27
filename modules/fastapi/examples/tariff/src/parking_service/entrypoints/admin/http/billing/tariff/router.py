"""Маршруты тарифов админки `/admin/v1/tariffs`."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from parking_service.domains.billing.tariff.commands import DeactivateTariff, SetDefaultTariff
from parking_service.domains.billing.tariff.service import TariffService
from parking_service.entrypoints.admin.http.auth.dependencies import Scope, ensure_partner_allowed, require
from parking_service.entrypoints.admin.http.auth.permissions import AdminPermission
from parking_service.entrypoints.admin.http.billing.tariff.dependencies import (
    create_tariff_workflow,
    deactivate_tariff,
    set_default_tariff,
    tariff_service,
)
from parking_service.entrypoints.admin.http.billing.tariff.mapper import (
    to_list,
    to_params,
    to_patch,
    to_read,
    to_search,
)
from parking_service.entrypoints.admin.http.billing.tariff.schemas import TariffCreate, TariffRead, TariffUpdate
from parking_service.entrypoints.http.json_body import require_json
from parking_service.entrypoints.http.pagination import PageDep
from parking_service.entrypoints.http.path import MAX_ID, RecordId
from parking_service.entrypoints.http.responses import DataResponse, ListResponse, documented
from parking_service.workflows.create_tariff_workflow import CreateTariffWorkflow

router = APIRouter(prefix="/admin/v1/tariffs", tags=["tariffs"])

view = Depends(require(AdminPermission.TARIFFS_VIEW))
create = Depends(require(AdminPermission.TARIFFS_CREATE))
update = Depends(require(AdminPermission.TARIFFS_UPDATE))
json_body = Depends(require_json)


@router.get("", dependencies=[view])
async def index(
    scope: Scope,
    page: PageDep,
    service: Annotated[TariffService, Depends(tariff_service)],
    partner_id: Annotated[int | None, Query(gt=0, le=MAX_ID)] = None,
) -> ListResponse[TariffRead]:
    """Тарифы партнёров скоупа, новые первыми; чужой `partner_id` — 403."""
    ensure_partner_allowed(scope, partner_id)
    paginated = await service.paginated(to_search(scope, page, partner_id))
    return to_list(paginated, page)


@router.get("/{tariff_id}", dependencies=[view], responses=documented(404))
async def view_tariff(
    tariff_id: RecordId, scope: Scope, service: Annotated[TariffService, Depends(tariff_service)]
) -> DataResponse[TariffRead]:
    """Тариф по id; чужой — 404."""
    return DataResponse(data=to_read(await service.get_by_id(tariff_id, scope)))


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    dependencies=[create, json_body],
    responses=documented(400, 413, 415, 502, 503, 504),
)
async def create_tariff(
    body: TariffCreate, scope: Scope, workflow: Annotated[CreateTariffWorkflow, Depends(create_tariff_workflow)]
) -> DataResponse[TariffRead]:
    """Новый тариф партнёра скоупа; партнёр не найден, отключён или цена выше лимита — 422."""
    ensure_partner_allowed(scope, body.partner_id)
    return DataResponse(data=to_read(await workflow.execute(to_params(body))))


@router.patch("/{tariff_id}", dependencies=[update, json_body], responses=documented(400, 404, 413, 415))
async def update_tariff(
    tariff_id: RecordId,
    body: TariffUpdate,
    scope: Scope,
    service: Annotated[TariffService, Depends(tariff_service)],
) -> DataResponse[TariffRead]:
    """Частичное обновление названия и доп. времени."""
    return DataResponse(data=to_read(await service.update(tariff_id, scope, to_patch(body))))


@router.post("/{tariff_id}/set-default", dependencies=[update], responses=documented(404))
async def set_default(
    tariff_id: RecordId, scope: Scope, command: Annotated[SetDefaultTariff, Depends(set_default_tariff)]
) -> DataResponse[TariffRead]:
    """Тариф по умолчанию у партнёра; отключённый — 422."""
    return DataResponse(data=to_read(await command.execute(tariff_id, scope)))


@router.post("/{tariff_id}/deactivate", dependencies=[update], responses=documented(404))
async def deactivate(
    tariff_id: RecordId, scope: Scope, command: Annotated[DeactivateTariff, Depends(deactivate_tariff)]
) -> DataResponse[TariffRead]:
    """Отключение тарифа; уже отключённый — 422."""
    return DataResponse(data=to_read(await command.execute(tariff_id, scope)))
