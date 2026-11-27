import httpx

from tests.api.conftest import Probe


async def test_live_without_dependencies(client: httpx.AsyncClient) -> None:
    response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "ok"


async def test_ready_503_without_the_cause(client: httpx.AsyncClient, probe: Probe) -> None:
    probe.error = OSError("connection refused to db:5432")

    response = await client.get("/health/ready")

    assert response.status_code == 503
    assert "5432" not in response.text


async def test_metrics_in_prometheus_format(client: httpx.AsyncClient) -> None:
    response = await client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/plain")
