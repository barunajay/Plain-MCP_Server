"""
Apollo Pharmacy MCP Server - API Gateway Connector
Persistent httpx.AsyncClient with API key auth, retry logic, and connection reuse.
Connects to the Apollo REST API Gateway (internal VNet endpoint on Azure).
"""
from __future__ import annotations

import logging

import httpx

from apollo_mcp.config import get_settings
from apollo_mcp.utils.retry import async_retry

log = logging.getLogger(__name__)

_client: httpx.AsyncClient | None = None


async def init_api_client() -> None:
    """
    Initialise the shared httpx client.
    Called once at server startup; reuses connections for the server lifetime.
    """
    global _client
    cfg = get_settings().api_gateway

    log.info("Initialising API Gateway client", extra={"base_url": cfg.base_url})

    _client = httpx.AsyncClient(
        base_url=cfg.base_url,
        headers={
            "X-API-Key": cfg.api_key.get_secret_value(),
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"apollo-mcp-server/{get_settings().server_version}",
        },
        timeout=httpx.Timeout(cfg.timeout_seconds),
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
    )
    log.info("API Gateway client ready")


async def close_api_client() -> None:
    """Close the HTTP client connection pool on server shutdown."""
    global _client
    if _client:
        await _client.aclose()
        _client = None
        log.info("API Gateway client closed")


def _get_client() -> httpx.AsyncClient:
    if _client is None:
        raise RuntimeError("API Gateway client not initialised. Call init_api_client() first.")
    return _client


@async_retry(max_attempts=3, backoff_factor=0.5)
async def api_get(path: str, params: dict | None = None) -> dict:
    """
    Perform an authenticated GET request against the API Gateway.

    Args:
        path:   Relative URL path, e.g. "/inventory/medicines/123/stock"
        params: Optional query string parameters

    Returns:
        Parsed JSON response body as a dict.
    """
    response = await _get_client().get(path, params=params)
    response.raise_for_status()
    return response.json()


@async_retry(max_attempts=3, backoff_factor=0.5)
async def api_post(path: str, payload: dict) -> dict:
    """
    Perform an authenticated POST request against the API Gateway.

    Args:
        path:    Relative URL path, e.g. "/prescriptions/verify"
        payload: JSON request body

    Returns:
        Parsed JSON response body as a dict.
    """
    response = await _get_client().post(path, json=payload)
    response.raise_for_status()
    return response.json()


@async_retry(max_attempts=3, backoff_factor=0.5)
async def api_put(path: str, payload: dict) -> dict:
    """PUT request helper."""
    response = await _get_client().put(path, json=payload)
    response.raise_for_status()
    return response.json()


@async_retry(max_attempts=3, backoff_factor=0.5)
async def api_delete(path: str) -> dict:
    """DELETE request helper."""
    response = await _get_client().delete(path)
    response.raise_for_status()
    return response.json()


async def health_check() -> bool:
    """Return True if the API Gateway is reachable."""
    try:
        await api_get("/health")
        return True
    except Exception as exc:
        log.error("API Gateway health check failed: %s", exc)
        return False
