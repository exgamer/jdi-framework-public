"""Маршруты ставок НДС админки `/admin/v1/vat-rates` — справочник без владельца: скоупа партнёров нет, право — на
каждом маршруте; аутентификация — на роутере аудитории."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from parking_service.domains.billing.vatrate.service import VatRateService
from parking_service.entrypoints.admin.http.auth.dependencies import require
from parking_service.entrypoints.admin.http.auth.permissions import AdminPermission
from parking_service.entrypoints.admin.http.billing.vatrate.dependencies import vat_rate_service
from parking_service.entrypoints.admin.http.billing.vatrate.mapper import to_new, to_read
from parking_service.entrypoints.admin.http.billing.vatrate.schemas import VatRateCreate, VatRateRead
from parking_service.entrypoints.http.json_body import require_json
from parking_service.entrypoints.http.path import RecordId
from parking_service.entrypoints.http.responses import DataResponse, documented

router = APIRouter(prefix="/admin/v1/vat-rates", tags=["vat-rates"])

VatRateServiceDep = Annotated[VatRateService, Depends(vat_rate_service)]


@router.get(
    "/{vat_rate_id}", dependencies=[Depends(require(AdminPermission.VAT_RATES_VIEW))], responses=documented(404)
)
async def view_vat_rate(vat_rate_id: RecordId, service: VatRateServiceDep) -> DataResponse[VatRateRead]:
    return DataResponse(data=to_read(await service.get_by_id(vat_rate_id)))


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require(AdminPermission.VAT_RATES_CREATE)), Depends(require_json)],
    responses=documented(400, 413, 415),
)
async def create_vat_rate(body: VatRateCreate, service: VatRateServiceDep) -> DataResponse[VatRateRead]:
    return DataResponse(data=to_read(await service.create(to_new(body))))
