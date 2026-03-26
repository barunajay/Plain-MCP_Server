"""
Apollo Pharmacy MCP Server - Database Connector
Manages an asyncpg connection pool for PostgreSQL / Azure Database for PostgreSQL.
For Azure SQL (T-SQL), swap asyncpg for aioodbc with ODBC Driver 18.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import asyncpg

from apollo_mcp.config import get_settings

log = logging.getLogger(__name__)

_pool: asyncpg.Pool | None = None


async def init_db_pool() -> None:
    """
    Create the connection pool.
    Called once during server startup before any tools are invoked.
    """
    global _pool
    cfg = get_settings().db

    log.info(
        "Initialising database connection pool — host=%s db=%s max_pool=%d",
        cfg.host,
        cfg.name,
        cfg.pool_max_size,
    )

    _pool = await asyncpg.create_pool(
        host=cfg.host,
        port=cfg.port,
        database=cfg.name,
        user=cfg.user,
        password=cfg.password.get_secret_value(),
        min_size=cfg.pool_min_size,
        max_size=cfg.pool_max_size,
        # asyncpg accepts True/False or an SSLContext; "disable" -> False
        ssl=False if cfg.ssl_mode == "disable" else cfg.ssl_mode,
        command_timeout=30,
    )
    log.info("Database connection pool ready")


async def close_db_pool() -> None:
    """Gracefully close all pool connections on server shutdown."""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None
        log.info("Database connection pool closed")


@asynccontextmanager
async def db_connection() -> AsyncGenerator[asyncpg.Connection, None]:
    """
    Context manager that acquires a connection from the pool and releases it on exit.

    Usage:
        async with db_connection() as conn:
            rows = await conn.fetch("SELECT ...")
    """
    if _pool is None:
        raise RuntimeError("Database pool has not been initialised. Call init_db_pool() first.")
    async with _pool.acquire() as conn:
        yield conn


async def health_check() -> bool:
    """Return True if the database is reachable (used by /health endpoint)."""
    try:
        async with db_connection() as conn:
            await conn.fetchval("SELECT 1")
        return True
    except Exception as exc:
        log.error("Database health check failed: %s", exc)
        return False
