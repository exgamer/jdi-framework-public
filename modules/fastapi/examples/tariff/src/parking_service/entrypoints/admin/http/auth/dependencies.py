"""Аутентификация и права администратора на маршрутах: JWT — 401, нет права — 403, `partner_id` вне скоупа — 403."""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from parking_service.domains.billing.tariff.dto import PartnerScope
from parking_service.domains.identity.admin.dto import AuthSettings
from parking_service.domains.identity.admin.entity import Admin
from parking_service.domains.identity.admin.errors import InvalidTokenError
from parking_service.domains.identity.admin.repository import AdminUnitOfWorkFactory, TokenVerifier
from parking_service.domains.identity.admin.service import AdminAuthService
from parking_service.entrypoints.admin.http.auth.errors import AccessDeniedError
from parking_service.entrypoints.admin.http.auth.permissions import AdminPermission
from parking_service.entrypoints.http.wiring import not_wired, unit_of_work_factory

bearer = HTTPBearer(auto_error=False)


def token_verifier() -> TokenVerifier:
    not_wired("token_verifier")


def auth_settings() -> AuthSettings:
    not_wired("auth_settings")


def admin_auth_service(
    verifier: Annotated[TokenVerifier, Depends(token_verifier)],
    uows: Annotated[AdminUnitOfWorkFactory, Depends(unit_of_work_factory)],
    settings: Annotated[AuthSettings, Depends(auth_settings)],
) -> AdminAuthService:
    return AdminAuthService(verifier, uows, settings)


async def current_admin(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    service: Annotated[AdminAuthService, Depends(admin_auth_service)],
) -> Admin:
    """Администратор запроса; один раз на запрос (кэш зависимостей FastAPI)."""
    if credentials is None:
        raise InvalidTokenError("no bearer token")
    return await service.authenticate(credentials.credentials)


CurrentAdmin = Annotated[Admin, Depends(current_admin)]


def require(permission: AdminPermission) -> Callable[[Admin], Awaitable[Admin]]:
    """Зависимость маршрута «нужно право»: `dependencies=[Depends(require(AdminPermission.X))]`."""

    async def has_permission(admin: CurrentAdmin) -> Admin:
        if not admin.has_permission(permission):
            raise AccessDeniedError("недостаточно прав")
        return admin

    return has_permission


def partner_scope(admin: CurrentAdmin) -> PartnerScope:
    """Скоуп партнёров администратора: супер-администратор — все (явно), остальные — свои."""
    return PartnerScope.everyone() if admin.is_super_admin else PartnerScope.of(admin.allowed_partner_ids)


Scope = Annotated[PartnerScope, Depends(partner_scope)]


def ensure_partner_allowed(scope: PartnerScope, partner_id: int | None) -> None:
    """Чужой `partner_id` в query или теле — 403 (не 404: партнёра назвал сам клиент)."""
    if partner_id is not None and not scope.allows(partner_id):
        raise AccessDeniedError("нет доступа к партнёру")
