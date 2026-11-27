from collections.abc import Callable

import httpx

from parking_service.infrastructure.http.client import UpstreamTimeoutError, UpstreamUnavailableError
from tests.api.conftest import PARTNER_ADMIN
from tests.fakes import FakePriceLimitRepository

Headers = Callable[[int], dict[str, str]]
NEW = {"partner_id": 10, "name": "Дневной", "currency": "KZT", "price": 500}


async def test_every_response_has_request_id_and_nosniff(client: httpx.AsyncClient) -> None:
    response = await client.get("/health/live", headers={"X-Request-ID": "abc-1"})

    assert response.headers["X-Request-ID"] == "abc-1"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Content-Type"].startswith("application/json")


async def test_request_id_of_a_foreign_form_is_replaced(client: httpx.AsyncClient) -> None:
    response = await client.get("/health/live", headers={"X-Request-ID": "a b\tc"})

    assert response.headers["X-Request-ID"] != "a b\tc"


async def test_unknown_route_404_and_wrong_method_405_with_allow(client: httpx.AsyncClient) -> None:
    missing = await client.get("/nope")
    wrong = await client.delete("/admin/v1/tariffs")

    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"
    assert wrong.status_code == 405
    assert wrong.headers["Allow"] == "GET, HEAD, POST"


async def test_body_errors(client: httpx.AsyncClient, as_admin: Headers) -> None:
    url, headers = "/admin/v1/tariffs", as_admin(PARTNER_ADMIN)
    json_headers = headers | {"Content-Type": "application/json"}

    not_json = await client.post(url, content=b"name=x", headers=headers | {"Content-Type": "text/plain"})
    broken = await client.post(url, content=b"{", headers=json_headers)
    array = await client.post(url, content=b"[]", headers=json_headers)
    repeated = await client.post(url, content=b'{"partner_id": 10, "partner_id": 20}', headers=json_headers)
    huge = await client.post(url, content=b"{" + b" " * (1 << 20) + b"}", headers=json_headers)

    assert not_json.status_code == 415
    assert broken.status_code == 400
    assert array.status_code == 400
    assert repeated.status_code == 400
    assert huge.status_code == 413
    assert huge.json()["error"]["code"] == "payload_too_large"


async def test_registry_failures_map_to_gateway_codes(
    client: httpx.AsyncClient, as_admin: Headers, limits: FakePriceLimitRepository
) -> None:
    codes = []
    for error in (UpstreamUnavailableError("down"), UpstreamTimeoutError("slow")):
        limits.error = error
        codes.append((await client.post("/admin/v1/tariffs", json=NEW, headers=as_admin(PARTNER_ADMIN))).status_code)

    assert codes == [503, 504]


async def test_schema_is_served_when_enabled(client: httpx.AsyncClient) -> None:
    response = await client.get("/swagger/doc.json")

    assert response.status_code == 200
    assert "/admin/v1/tariffs" in response.json()["paths"]
