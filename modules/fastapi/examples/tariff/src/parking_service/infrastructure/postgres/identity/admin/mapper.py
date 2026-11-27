"""Модель хранения администратора → сущность домена."""

from parking_service.domains.identity.admin.entity import Admin
from parking_service.domains.identity.admin.enums import SystemRole
from parking_service.infrastructure.postgres.identity.admin.models import AdminModel


def roles_of(raw: object) -> frozenset[SystemRole]:
    """Роли из JSON-массива: известные — члены перечисления, прочие значения отбрасываются."""
    if not isinstance(raw, list):
        return frozenset()
    known = {role.value: role for role in SystemRole}
    return frozenset(known[item] for item in raw if isinstance(item, str) and item in known)


def model_to_entity(model: AdminModel) -> Admin:
    return Admin(id=model.id, system_roles=roles_of(model.system_roles), revoked_at=model.revoked_at)
