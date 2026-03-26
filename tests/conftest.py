"""
Shared pytest fixtures for the Apollo Pharmacy MCP Server test suite.
Uses environment-variable overrides so tests never touch real backends.
"""
from __future__ import annotations

import os
import pytest

# ---------------------------------------------------------------------------
# Patch env vars BEFORE any apollo_mcp module is imported
# ---------------------------------------------------------------------------
os.environ.update(
    {
        "DB_HOST": "localhost",
        "DB_NAME": "test_db",
        "DB_USER": "test_user",
        "DB_PASSWORD": "test_password",
        "DB_SSL_MODE": "disable",
        "API_GW_BASE_URL": "http://api-gateway.test",
        "API_GW_API_KEY": "test-api-key",
        "APOLLO_APP_BASE_URL": "http://apollo-app.test",
        "APOLLO_APP_CLIENT_ID": "test-client",
        "APOLLO_APP_CLIENT_SECRET": "test-secret",
        "APOLLO_APP_TOKEN_URL": "http://auth.test/oauth/token",
        "SERVER_LOG_FORMAT": "text",
        "SERVER_LOG_LEVEL": "DEBUG",
    }
)

from apollo_mcp.config import get_settings  # noqa: E402

# Invalidate the lru_cache so patched env vars take effect
get_settings.cache_clear()


@pytest.fixture(autouse=True)
def reset_settings_cache():
    """Clear the settings cache before each test so env-var patches take effect."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
