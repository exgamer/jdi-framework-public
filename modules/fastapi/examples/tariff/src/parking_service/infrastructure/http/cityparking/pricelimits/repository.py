"""Реестр лимитов цен cityparking."""

from collections.abc import Callable

import httpx
from pydantic import BaseModel, ConfigDict

from parking_service.domains.billing.tariff.entity import PriceLimit
from parking_service.infrastructure.http.client import UpstreamStatusError, get_json

NOT_FOUND = 404


class PriceLimitData(BaseModel):
    model_config = ConfigDict(frozen=True)

    partner_id: int
    max_price: int


class PriceLimitResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    data: PriceLimitData


class CityParkingPriceLimitRepository:
    """Лимит цены партнёра из реестра cityparking: только путь и формат ответа; 404 — лимит не задан (None).

    Author: First Last <name@example.com>
    """

    def __init__(self, client: httpx.AsyncClient, request_id: Callable[[], str | None]) -> None:
        self._client = client
        self._request_id = request_id

    async def get_by_partner_id(self, partner_id: int) -> PriceLimit | None:
        path = f"/api/v1/partners/{partner_id}/price-limit"
        try:
            response = await get_json(self._client, path, PriceLimitResponse, self._request_id())
        except UpstreamStatusError as err:
            if err.status == NOT_FOUND:
                return None
            raise
        return PriceLimit(partner_id=response.data.partner_id, max_price=response.data.max_price)
