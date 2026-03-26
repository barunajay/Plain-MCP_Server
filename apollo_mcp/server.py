"""
Apollo Pharmacy MCP Server - Entry Point

Run via:
    python -m apollo_mcp.server
    or the installed console script:
    apollo-mcp-server
"""
from __future__ import annotations

import asyncio
import logging
import sys

from mcp.server.fastmcp import FastMCP

from apollo_mcp.config import get_settings
from apollo_mcp.connectors.apollo_app import close_apollo_client
from apollo_mcp.connectors.api_gateway import close_api_client, init_api_client
from apollo_mcp.connectors.database import close_db_pool, init_db_pool
from apollo_mcp.utils.logging_config import configure_logging

log = logging.getLogger(__name__)

# Global FastMCP instance — tools register against this in register_all_tools()
mcp = FastMCP("apollo-pharmacy-mcp")


async def _startup() -> None:
    await asyncio.gather(
        init_db_pool(),
        init_api_client(),
    )


async def _shutdown() -> None:
    await asyncio.gather(
        close_db_pool(),
        close_api_client(),
        close_apollo_client(),
        return_exceptions=True,
    )


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)

    log.info(
        "Apollo Pharmacy MCP Server starting — %s v%s",
        settings.server_name,
        settings.server_version,
    )

    try:
        await _startup()
    except Exception as exc:
        # Non-fatal: log the error and continue — the server will still respond to
        # MCP protocol messages; individual tool calls will fail gracefully if a
        # backend is unavailable. In production, fix the connection before deploying.
        log.warning(
            "One or more backends unavailable at startup (tools may fail): %s", exc
        )

    # Register tools after connectors are ready
    from apollo_mcp.tools.registry import register_all_tools
    register_all_tools(mcp)

    log.info("Apollo Pharmacy MCP Server ready — waiting for client connection")

    try:
        await mcp.run_stdio_async()
    except Exception as exc:
        log.error("MCP server error: %s", exc, exc_info=True)
    finally:
        log.info("Shutting down Apollo Pharmacy MCP Server")
        await _shutdown()
        log.info("Shutdown complete")


def main_sync() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    main_sync()
