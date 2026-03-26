"""
Apollo Pharmacy MCP Tools - Registry
Registers all tool groups onto a FastMCP instance.
"""
from __future__ import annotations

import logging
from mcp.server.fastmcp import FastMCP

log = logging.getLogger(__name__)


def register_all_tools(mcp: FastMCP) -> None:
    """Register every Apollo Pharmacy tool group onto the given FastMCP instance."""
    from apollo_mcp.tools import pharmacy_tools, patient_tools, order_tools, admin_tools

    pharmacy_tools._register(mcp)
    patient_tools._register(mcp)
    order_tools._register(mcp)
    admin_tools._register(mcp)

    log.info("All Apollo Pharmacy MCP tools registered")
