"""
Apollo Pharmacy MCP Server - Internal Apollo Application Connector
Uses OAuth 2.0 client-credentials flow with automatic token refresh.
The internal app runs on a private VNet endpoint within Azure.
"""
from __future__ import annotations

import logging
import time

import httpx

from apollo_mcp.config import get_settings
from apollo_mcp.utils.retry import async_retry

log = logging.getLogger(__name__)

# Refresh the token this many seconds before it actually expires
_TOKEN_REFRESH_BUFFER_SECS = 60


class ApolloAppClient:
    """
    HTTP client for the internal Apollo Application.

    Handles OAuth 2.0 client-credentials flow transparently:
    - Fetches a token on first use
    - Renews it automatically before expiry (with a 60-second buffer)
    - All requests include a Bearer token header
    """

    def __init__(self) -> None:
        self._cfg = get_settings().apollo_app
        self._http = httpx.AsyncClient(
            base_url=self._cfg.base_url,
            timeout=httpx.Timeout(self._cfg.timeout_seconds),
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": f"apollo-mcp-server/{get_settings().server_version}",
            },
        )
        self._token: str | None = None
        self._token_expires_at: float = 0.0

    async def _ensure_valid_token(self) -> None:
        """Fetch or refresh the OAuth token when it is missing or near expiry."""
        if self._token and time.monotonic() < self._token_expires_at - _TOKEN_REFRESH_BUFFER_SECS:
            return  # token still valid

        log.debug("Fetching new OAuth token from %s", self._cfg.token_url)
        async with httpx.AsyncClient(timeout=30) as token_client:
            resp = await token_client.post(
                self._cfg.token_url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self._cfg.client_id,
                    "client_secret": self._cfg.client_secret.get_secret_value(),
                    "scope": "pharmacy:read pharmacy:write",
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            resp.raise_for_status()

        token_data = resp.json()
        self._token = token_data["access_token"]
        expires_in: int = token_data.get("expires_in", 3600)
        self._token_expires_at = time.monotonic() + expires_in
        log.debug("OAuth token obtained; expires in %ds", expires_in)

    def _auth_header(self) -> dict:
        return {"Authorization": f"Bearer {self._token}"}

    @async_retry(max_attempts=3, backoff_factor=0.5)
    async def get(self, path: str, params: dict | None = None) -> dict:
        """Authenticated GET request to the internal Apollo app."""
        await self._ensure_valid_token()
        resp = await self._http.get(path, params=params, headers=self._auth_header())
        resp.raise_for_status()
        return resp.json()

    @async_retry(max_attempts=3, backoff_factor=0.5)
    async def post(self, path: str, payload: dict) -> dict:
        """Authenticated POST request to the internal Apollo app."""
        await self._ensure_valid_token()
        resp = await self._http.post(path, json=payload, headers=self._auth_header())
        resp.raise_for_status()
        return resp.json()

    @async_retry(max_attempts=3, backoff_factor=0.5)
    async def put(self, path: str, payload: dict) -> dict:
        """Authenticated PUT request to the internal Apollo app."""
        await self._ensure_valid_token()
        resp = await self._http.put(path, json=payload, headers=self._auth_header())
        resp.raise_for_status()
        return resp.json()

    async def close(self) -> None:
        await self._http.aclose()

    async def health_check(self) -> bool:
        try:
            await self.get("/health")
            return True
        except Exception as exc:
            log.error("Apollo App health check failed: %s", exc)
            return False


# Module-level singleton — initialised lazily on first access
_apollo_client: ApolloAppClient | None = None


def get_apollo_client() -> ApolloAppClient:
    """Return the shared ApolloAppClient singleton, creating it on first call."""
    global _apollo_client
    if _apollo_client is None:
        _apollo_client = ApolloAppClient()
    return _apollo_client


async def close_apollo_client() -> None:
    global _apollo_client
    if _apollo_client:
        await _apollo_client.close()
        _apollo_client = None
        log.info("Apollo App client closed")
