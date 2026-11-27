from datetime import timedelta

import httpx
import pytest
from fastapi import APIRouter, FastAPI

from parking_service.entrypoints.admin.http.router import router as admin_router
from tests.api.conftest import PARTNER_ADMIN
from tests.support import Keys, new_keys, token


@pytest.mark.parametrize(
    "authorization",
    ["", "Basic dXNlcjpwYXNz", "Bearer garbage"],
    ids=["missing", "not-bearer", "garbage"],
)
async def test_without_a_valid_token_401(client: httpx.AsyncClient, authorization: str) -> None:
    response = await client.get("/admin/v1/tariffs", headers={"Authorization": authorization} if authorization else {})

    assert response.status_code == 401
    assert response.json() == {"error": {"code": "unauthorized", "message": "требуется аутентификация"}}


async def test_expired_foreign_key_and_foreign_guard_401(client: httpx.AsyncClient, keys: Keys) -> None:
    tokens = [
        token(keys, sub=str(PARTNER_ADMIN), expires_in=timedelta(seconds=-60)),
        token(new_keys(), sub=str(PARTNER_ADMIN)),
        token(keys, sub=str(PARTNER_ADMIN), guard="other"),
        token(keys, sub="999"),
    ]
    for raw in tokens:
        response = await client.get("/admin/v1/tariffs", headers={"Authorization": f"Bearer {raw}"})
        assert response.status_code == 401


async def test_a_route_without_its_own_permission_still_needs_a_token(app: FastAPI, client: httpx.AsyncClient) -> None:
    probe = APIRouter(prefix="/admin/v1")

    @probe.get("/probe")
    async def probe_route() -> dict[str, str]:
        return {"status": "ok"}

    audience = APIRouter(
        dependencies=admin_router.dependencies
    )  # роутер аудитории как есть, маршрут — без своего права
    audience.include_router(probe)
    app.include_router(audience)

    response = await client.get("/admin/v1/probe")

    assert response.status_code == 401
