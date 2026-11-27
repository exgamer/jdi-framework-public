"""Фейки хранилищ в памяти: та же семантика, что у репозиториев Postgres (скоуп, условные переходы, None — не найдено)."""

from dataclasses import dataclass, field, replace
from types import TracebackType
from typing import Self

from parking_service.common.currency import Currency
from parking_service.common.unset import UNSET
from parking_service.domains.billing.tariff.dto import Paginated, PartnerScope, Patch, Search, TariffState
from parking_service.domains.billing.tariff.entity import PriceLimit, Tariff
from parking_service.domains.billing.tariff.errors import TariffStateChangedError
from parking_service.domains.identity.admin.entity import Admin
from parking_service.domains.identity.partner.entity import Partner


@dataclass(slots=True)
class StoredTariff:
    id: int
    partner_id: int
    name: str
    currency: Currency
    grace_minutes: int
    price: int
    is_default: bool = False
    is_active: bool = True

    def entity(self) -> Tariff:
        return Tariff.restore(
            id=self.id,
            partner_id=self.partner_id,
            name=self.name,
            currency=self.currency,
            grace_minutes=self.grace_minutes,
            price=self.price,
            state=TariffState(is_default=self.is_default, is_active=self.is_active),
        )


class InMemoryTariffRepository:
    def __init__(self) -> None:
        self.rows: dict[int, StoredTariff] = {}

    def add(self, row: StoredTariff) -> StoredTariff:
        self.rows[row.id] = row
        return row

    async def get_by_id(self, tariff_id: int, scope: PartnerScope) -> Tariff | None:
        row = self.rows.get(tariff_id)
        return row.entity() if row and scope.allows(row.partner_id) else None

    async def get_default_by_partner_id(self, partner_id: int) -> Tariff | None:
        return next((r.entity() for r in self.rows.values() if r.partner_id == partner_id and r.is_default), None)

    async def paginated(self, search: Search) -> Paginated:
        rows = sorted(
            (
                r
                for r in self.rows.values()
                if search.scope.allows(r.partner_id) and search.partner_id in (None, r.partner_id)
            ),
            key=lambda r: -r.id,
        )
        start = (search.page - 1) * search.per_page
        return Paginated(items=[r.entity() for r in rows[start : start + search.per_page]], total=len(rows))

    async def create(self, tariff: Tariff) -> Tariff:
        row = StoredTariff(
            id=max(self.rows, default=0) + 1,
            partner_id=tariff.partner_id,
            name=tariff.name,
            currency=tariff.currency,
            grace_minutes=tariff.grace_minutes,
            price=tariff.price,
            is_default=tariff.is_default,
            is_active=tariff.is_active,
        )
        return self.add(row).entity()

    async def update(self, tariff_id: int, patch: Patch) -> Tariff | None:
        row = self.rows.get(tariff_id)
        if row is None:
            return None
        if patch.name is not UNSET:
            row.name = patch.name
        if patch.grace_minutes is not UNSET:
            row.grace_minutes = patch.grace_minutes
        return row.entity()

    async def make_default(self, tariff_id: int) -> None:
        row = self.rows.get(tariff_id)
        if row is None or not row.is_active or row.is_default:
            raise TariffStateChangedError
        row.is_default = True

    async def unset_default(self, tariff_id: int) -> None:
        row = self.rows.get(tariff_id)
        if row is None or not row.is_default:
            raise TariffStateChangedError
        row.is_default = False

    async def deactivate(self, tariff_id: int) -> None:
        row = self.rows.get(tariff_id)
        if row is None or not row.is_active:
            raise TariffStateChangedError
        row.is_active, row.is_default = False, False


class InMemoryPartnerRepository:
    def __init__(self) -> None:
        self.rows: dict[int, Partner] = {}

    async def get_by_id(self, partner_id: int) -> Partner | None:
        return self.rows.get(partner_id)


class InMemoryAdminRepository:
    def __init__(self) -> None:
        self.rows: dict[int, Admin] = {}

    async def get_by_id(self, admin_id: int) -> Admin | None:
        admin = self.rows.get(admin_id)
        return None if admin is None else replace(admin, permissions=frozenset(), allowed_partner_ids=frozenset())

    async def get_permission_names(self, admin_id: int) -> frozenset[str]:
        return self.rows[admin_id].permissions

    async def get_allowed_partner_ids(self, admin_id: int) -> frozenset[int]:
        return self.rows[admin_id].allowed_partner_ids


class FakeUnitOfWork:
    """Все хранилища в памяти, счётчик фиксаций и открытых единиц: сценарий фиксирует сам — тест видит, сколько раз;
    фабрика единиц работы в тестах — `lambda: uow`, `open` — сколько единиц открыто сейчас."""

    def __init__(self) -> None:
        self.tariffs = InMemoryTariffRepository()
        self.partners = InMemoryPartnerRepository()
        self.admins = InMemoryAdminRepository()
        self.commits = 0
        self.open = 0

    async def __aenter__(self) -> Self:
        self.open += 1
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        self.open -= 1

    async def commit(self) -> None:
        self.commits += 1


@dataclass
class FakePriceLimitRepository:
    """`watch` — единица работы, открытые единицы которой запоминаются на каждый вызов (`open_at_call`)."""

    limits: dict[int, PriceLimit] = field(default_factory=dict)
    calls: list[int] = field(default_factory=list)
    error: Exception | None = None
    watch: FakeUnitOfWork | None = None
    open_at_call: list[int] = field(default_factory=list)

    async def get_by_partner_id(self, partner_id: int) -> PriceLimit | None:
        self.calls.append(partner_id)
        if self.watch is not None:
            self.open_at_call.append(self.watch.open)
        if self.error:
            raise self.error
        return self.limits.get(partner_id)
