from collections.abc import Callable

import httpx
import pytest
from fastapi import FastAPI

from parking_service.domains.billing.vatrate.service import VatRateService
from parking_service.entrypoints.admin.http.billing.vatrate.dependencies import vat_rate_service
from tests.api.conftest import PARTNER_ADMIN, SUPER_ADMIN
from tests.unit.domains.billing.vatrate.fakes import FakeVatRateUnitOfWork

Headers = Callable[[int], dict[str, str]]


@pytest.fixture(autouse=True)
def vat_rates(app: FastAPI) -> FakeVatRateUnitOfWork:
    uow = FakeVatRateUnitOfWork()
    app.dependency_overrides[vat_rate_service] = lambda: VatRateService(uow)
    return uow


async def test_create_then_view(client: httpx.AsyncClient, as_admin: Headers) -> None:
    created = await client.post(
        "/admin/v1/vat-rates", json={"name": "Стандартная", "percent": 12}, headers=as_admin(SUPER_ADMIN)
    )
    viewed = await client.get("/admin/v1/vat-rates/1", headers=as_admin(SUPER_ADMIN))

    assert created.status_code == 201
    assert viewed.json() == {"data": {"id": 1, "name": "Стандартная", "percent": 12}}


async def test_percent_bounds(client: httpx.AsyncClient, as_admin: Headers) -> None:
    response = await client.post(
        "/admin/v1/vat-rates", json={"name": "x", "percent": 101}, headers=as_admin(SUPER_ADMIN)
    )

    assert response.status_code == 422
    assert list(response.json()["error"]["fields"]) == ["percent"]


async def test_without_the_permission_403(client: httpx.AsyncClient, as_admin: Headers) -> None:
    response = await client.get("/admin/v1/vat-rates/1", headers=as_admin(PARTNER_ADMIN))

    assert response.status_code == 403
