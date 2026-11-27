from collections.abc import Callable

import httpx
import pytest

from parking_service.domains.billing.tariff.entity import PriceLimit
from tests.api.conftest import PARTNER_ADMIN, SUPER_ADMIN, VIEWER
from tests.fakes import FakePriceLimitRepository, FakeUnitOfWork
from tests.support import tariff_row

Headers = Callable[[int], dict[str, str]]
NEW = {"partner_id": 10, "name": "Дневной", "currency": "KZT", "grace_minutes": 15, "price": 500}


@pytest.fixture(autouse=True)
def tariffs(uow: FakeUnitOfWork) -> None:
    uow.tariffs.add(tariff_row(1, partner_id=10, is_default=True))
    uow.tariffs.add(tariff_row(2, partner_id=10))
    uow.tariffs.add(tariff_row(3, partner_id=20))


async def test_list_is_scoped_newest_first(client: httpx.AsyncClient, as_admin: Headers) -> None:
    response = await client.get("/admin/v1/tariffs", headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 200
    body = response.json()
    assert [t["id"] for t in body["data"]] == [2, 1]
    assert body["meta"] == {"page": 1, "per_page": 20, "total": 2}


async def test_super_admin_sees_every_partner(client: httpx.AsyncClient, as_admin: Headers) -> None:
    response = await client.get("/admin/v1/tariffs", params={"per_page": 2, "page": 2}, headers=as_admin(SUPER_ADMIN))

    assert [t["id"] for t in response.json()["data"]] == [1]
    assert response.json()["meta"]["total"] == 3


async def test_foreign_partner_filter_is_forbidden(client: httpx.AsyncClient, as_admin: Headers) -> None:
    response = await client.get("/admin/v1/tariffs", params={"partner_id": 20}, headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


@pytest.mark.parametrize(("name", "value"), [("page", 10_001), ("per_page", 101), ("per_page", 0)])
async def test_page_bounds(client: httpx.AsyncClient, as_admin: Headers, name: str, value: int) -> None:
    response = await client.get("/admin/v1/tariffs", params={name: value}, headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 422
    assert name in response.json()["error"]["fields"]


async def test_foreign_tariff_is_not_found(client: httpx.AsyncClient, as_admin: Headers) -> None:
    response = await client.get("/admin/v1/tariffs/3", headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "тариф не найден"}}


@pytest.mark.parametrize("raw", ["0", "abc", str(2**63)])
async def test_invalid_path_id_is_a_field_error(client: httpx.AsyncClient, as_admin: Headers, raw: str) -> None:
    response = await client.get(f"/admin/v1/tariffs/{raw}", headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 422
    assert list(response.json()["error"]["fields"]) == ["tariff_id"]


async def test_create_returns_the_new_tariff(client: httpx.AsyncClient, as_admin: Headers) -> None:
    response = await client.post("/admin/v1/tariffs", json=NEW, headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 201
    assert response.json()["data"] | {"id": 0} == NEW | {"id": 0, "is_default": False, "is_active": True}


async def test_create_calls_the_registry_with_no_unit_of_work_open(
    client: httpx.AsyncClient, as_admin: Headers, uow: FakeUnitOfWork, limits: FakePriceLimitRepository
) -> None:
    limits.watch = uow

    response = await client.post("/admin/v1/tariffs", json=NEW, headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 201
    assert limits.open_at_call == [0]  # аутентификация и чтение партнёра закрыты до вызова реестра
    assert uow.open == 0


async def test_create_for_a_foreign_partner_is_forbidden(client: httpx.AsyncClient, as_admin: Headers) -> None:
    response = await client.post("/admin/v1/tariffs", json=NEW | {"partner_id": 20}, headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 403


async def test_create_reports_fields(client: httpx.AsyncClient, as_admin: Headers) -> None:
    body = NEW | {"price": "500", "currency": "EUR", "extra": 1}

    response = await client.post("/admin/v1/tariffs", json=body, headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 422
    assert set(response.json()["error"]["fields"]) == {"price", "currency", "extra"}


async def test_create_above_the_limit_is_a_field_error(
    client: httpx.AsyncClient, as_admin: Headers, limits: FakePriceLimitRepository
) -> None:
    limits.limits[10] = PriceLimit(partner_id=10, max_price=100)

    response = await client.post("/admin/v1/tariffs", json=NEW, headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 422
    assert list(response.json()["error"]["fields"]) == ["price"]


async def test_patch_changes_only_sent_fields(client: httpx.AsyncClient, as_admin: Headers) -> None:
    response = await client.patch("/admin/v1/tariffs/2", json={"grace_minutes": 30}, headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 200
    assert response.json()["data"]["grace_minutes"] == 30
    assert response.json()["data"]["name"] == "Тариф 2"


async def test_patch_null_is_refused(client: httpx.AsyncClient, as_admin: Headers) -> None:
    response = await client.patch("/admin/v1/tariffs/2", json={"name": None}, headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 422
    assert list(response.json()["error"]["fields"]) == ["name"]


async def test_set_default_moves_the_flag(client: httpx.AsyncClient, as_admin: Headers, uow: FakeUnitOfWork) -> None:
    response = await client.post("/admin/v1/tariffs/2/set-default", headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 200
    assert response.json()["data"]["is_default"] is True
    assert not uow.tariffs.rows[1].is_default


async def test_deactivate_twice_is_refused(client: httpx.AsyncClient, as_admin: Headers) -> None:
    first = await client.post("/admin/v1/tariffs/2/deactivate", headers=as_admin(PARTNER_ADMIN))
    second = await client.post("/admin/v1/tariffs/2/deactivate", headers=as_admin(PARTNER_ADMIN))

    assert first.json()["data"]["is_active"] is False
    assert second.status_code == 422
    assert second.json()["error"] == {"code": "validation_failed", "message": "тариф отключён"}


async def test_route_permission_is_checked(client: httpx.AsyncClient, as_admin: Headers) -> None:
    view = await client.get("/admin/v1/tariffs/1", headers=as_admin(VIEWER))
    update = await client.post("/admin/v1/tariffs/1/deactivate", headers=as_admin(VIEWER))

    assert view.status_code == 200
    assert update.status_code == 403
