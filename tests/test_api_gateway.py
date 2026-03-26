"""Tests for the API Gateway connector using respx to mock httpx calls."""
from __future__ import annotations

import pytest
import respx
import httpx

import apollo_mcp.connectors.api_gateway as gw_module
from apollo_mcp.connectors.api_gateway import api_get, api_post


@pytest.fixture(autouse=True)
async def setup_client():
    """Initialise a real httpx.AsyncClient pointed at the test base URL."""
    await gw_module.init_api_client()
    yield
    await gw_module.close_api_client()


@pytest.mark.asyncio
@respx.mock
async def test_api_get_returns_json():
    respx.get("http://api-gateway.test/v1/inventory/medicines/MED001/stock").mock(
        return_value=httpx.Response(200, json={"medicine_id": "MED001", "stock": 42})
    )
    result = await api_get("/inventory/medicines/MED001/stock")
    assert result["stock"] == 42


@pytest.mark.asyncio
@respx.mock
async def test_api_post_sends_payload():
    route = respx.post("http://api-gateway.test/v1/prescriptions/verify").mock(
        return_value=httpx.Response(200, json={"valid": True})
    )
    result = await api_post(
        "/prescriptions/verify",
        {"prescription_id": "RX001", "patient_id": "PAT001"},
    )
    assert result["valid"] is True
    assert route.called


@pytest.mark.asyncio
@respx.mock
async def test_api_get_raises_on_4xx():
    respx.get("http://api-gateway.test/v1/not-found").mock(
        return_value=httpx.Response(404, json={"error": "Not found"})
    )
    with pytest.raises(httpx.HTTPStatusError):
        await api_get("/not-found")
