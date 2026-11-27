"""Аутентификация администратора по JWT."""

from dataclasses import replace

from parking_service.domains.identity.admin.dto import AuthSettings
from parking_service.domains.identity.admin.entity import Admin
from parking_service.domains.identity.admin.errors import UnauthorizedError
from parking_service.domains.identity.admin.repository import AdminUnitOfWorkFactory, TokenVerifier


class AdminAuthService:
    """Администратор по токену: подпись и срок — верификатор, guard — настройка, отозванный или неизвестный — отказ;
    права и партнёры — из хранилища на каждый запрос (отзыв права действует сразу), своей короткой единицей работы: она
    закрыта до тела маршрута и не держит транзакцию запроса.

    Author: First Last <name@example.com>
    """

    def __init__(self, verifier: TokenVerifier, uows: AdminUnitOfWorkFactory, settings: AuthSettings) -> None:
        self._verifier = verifier
        self._uows = uows
        self._settings = settings

    async def authenticate(self, raw_token: str) -> Admin:
        claims = self._verifier.verify(raw_token)
        if claims.guard_name != self._settings.guard_name:
            raise UnauthorizedError(f"guard {claims.guard_name!r} is not accepted")
        async with self._uows() as uow:
            admin = await uow.admins.get_by_id(claims.admin_id)
            if admin is None or admin.revoked_at is not None:
                raise UnauthorizedError(f"admin not found or revoked (admin_id={claims.admin_id})")
            permissions = await uow.admins.get_permission_names(admin.id)
            partner_ids = await uow.admins.get_allowed_partner_ids(admin.id)
        return replace(admin, permissions=permissions, allowed_partner_ids=partner_ids)
