"""Роутер аудитории админки: аутентификация — на нём (новый маршрут защищён по умолчанию), право — на каждом маршруте
контекста. Без своего префикса: полный путь (`/admin/v1/...`) — у роутера контекста, шаблон маршрута в журнале, метриках
и `Allow` — целиком."""

from fastapi import APIRouter, Depends

from parking_service.entrypoints.admin.http.auth.dependencies import current_admin
from parking_service.entrypoints.admin.http.billing.tariff.router import router as tariff_router
from parking_service.entrypoints.admin.http.billing.vatrate.router import router as vat_rate_router
from parking_service.entrypoints.http.responses import documented

router = APIRouter(dependencies=[Depends(current_admin)], responses=documented(401, 403, 422, 500))
router.include_router(tariff_router)
router.include_router(vat_rate_router)
