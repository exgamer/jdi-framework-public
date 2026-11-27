import json
from collections.abc import Callable

import httpx
import pytest

from parking_service.domains.billing.tariff.entity import PriceLimit
from parking_service.infrastructure.http.cityparking.pricelimits.repository import CityParkingPriceLimitRepository
from parking_service.infrastructure.http.client import (
    UpstreamFailedError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
)


def repository(handler: Callable[[httpx.Request], httpx.Response]) -> CityParkingPriceLimitRepository:
    client = httpx.AsyncClient(base_url="http://registry", transport=httpx.MockTransport(handler))
    return CityParkingPriceLimitRepository(client, lambda: "rid-1")


async def test_limit_is_read_with_the_request_id() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": {"partner_id": 10, "max_price": 900}})

    limit = await repository(handler).get_by_partner_id(10)

    assert limit == PriceLimit(partner_id=10, max_price=900)
    assert seen[0].url.path == "/api/v1/partners/10/price-limit"
    assert seen[0].headers["X-Request-ID"] == "rid-1"


async def test_not_found_means_no_limit() -> None:
    assert await repository(lambda _: httpx.Response(404)).get_by_partner_id(10) is None


@pytest.mark.parametrize(
    "response",
    [httpx.Response(500), httpx.Response(200, content=b"<html>"), httpx.Response(200, content=json.dumps({"x": 1}))],
    ids=["error", "garbage", "wrong-shape"],
)
async def test_error_or_garbage_is_an_upstream_failure(response: httpx.Response) -> None:
    with pytest.raises(UpstreamFailedError):
        await repository(lambda _: response).get_by_partner_id(10)


async def test_timeout_and_unavailable_are_told_apart() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(UpstreamTimeoutError):
        await repository(timeout).get_by_partner_id(10)
    with pytest.raises(UpstreamUnavailableError):
        await repository(refused).get_by_partner_id(10)
