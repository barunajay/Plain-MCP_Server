"""
Apollo Pharmacy MCP Server - Centralised Configuration
All settings sourced from environment variables (or .env file in dev).
Pydantic SecretStr ensures passwords never appear in logs or tracebacks.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """PostgreSQL / Azure Database for PostgreSQL connection settings."""

    host: str = "localhost"
    port: int = 5432
    name: str = "apollo_pharmacy"
    user: str = "apollo_app_user"
    password: SecretStr = SecretStr("changeme")
    pool_min_size: int = 2
    pool_max_size: int = 10
    # "require" enforces TLS — mandatory for Azure-managed databases
    ssl_mode: Literal["disable", "allow", "prefer", "require", "verify-ca", "verify-full"] = "require"

    model_config = SettingsConfigDict(env_prefix="DB_", env_file=".env", env_file_encoding="utf-8", extra="ignore")


class ApiGatewaySettings(BaseSettings):
    """REST API Gateway connection settings."""

    base_url: str = "https://api-gateway.apollo.internal/v1"
    api_key: SecretStr = SecretStr("changeme")
    timeout_seconds: int = 30
    max_retries: int = 3

    model_config = SettingsConfigDict(env_prefix="API_GW_", env_file=".env", env_file_encoding="utf-8", extra="ignore")


class ApolloAppSettings(BaseSettings):
    """Internal Apollo Application — OAuth 2.0 client-credentials flow."""

    base_url: str = "https://app.apollo.internal/api"
    client_id: str = "mcp-server-client"
    client_secret: SecretStr = SecretStr("changeme")
    token_url: str = "https://auth.apollo.internal/oauth/token"
    timeout_seconds: int = 30

    model_config = SettingsConfigDict(env_prefix="APOLLO_APP_", env_file=".env", env_file_encoding="utf-8", extra="ignore")


class Settings(BaseSettings):
    """Top-level server settings; composes all sub-settings."""

    server_name: str = "apollo-pharmacy-mcp"
    server_version: str = "1.0.0"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # "json" for production (Azure Monitor ingestion), "text" for local dev
    log_format: Literal["json", "text"] = "json"

    db: DatabaseSettings = DatabaseSettings()
    api_gateway: ApiGatewaySettings = ApiGatewaySettings()
    apollo_app: ApolloAppSettings = ApolloAppSettings()

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton Settings instance."""
    return Settings()
