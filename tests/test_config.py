"""Tests for configuration loading and validation."""
from __future__ import annotations

import os
import pytest
from apollo_mcp.config import get_settings, Settings


def test_settings_load_from_env():
    """Settings are populated from environment variables."""
    settings = get_settings()
    assert settings.db.host == "localhost"
    assert settings.db.name == "test_db"
    assert settings.api_gateway.base_url == "http://api-gateway.test"


def test_secret_str_not_exposed():
    """SecretStr values must not be exposed via repr or str."""
    settings = get_settings()
    assert "test_password" not in repr(settings.db.password)
    assert "test_password" not in str(settings.db.password)


def test_secret_str_accessible_via_method():
    """SecretStr values are accessible via get_secret_value()."""
    settings = get_settings()
    assert settings.db.password.get_secret_value() == "test_password"


def test_invalid_log_level_raises(monkeypatch):
    """Invalid LOG_LEVEL should raise a validation error."""
    monkeypatch.setenv("SERVER_LOG_LEVEL", "VERBOSE")
    get_settings.cache_clear()
    with pytest.raises(Exception):
        get_settings()
