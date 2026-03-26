"""
Apollo Pharmacy MCP Tools - Store Administration & Reporting
"""
from __future__ import annotations

import json
import logging
from typing import Any

from apollo_mcp.connectors.api_gateway import api_get
from apollo_mcp.connectors.database import db_connection
from apollo_mcp.utils.sanitize import sanitize_id, sanitize_string

log = logging.getLogger(__name__)


def _json(data: Any) -> str:
    return json.dumps(data, default=str, indent=2)


def _register(mcp):
    """Called from server.py to attach tools to the FastMCP instance."""

    @mcp.tool()
    async def list_stores(city: str = "") -> str:
        """
        List all active Apollo Pharmacy stores, optionally filtered by city.

        Args:
            city: Optional city name filter (partial match supported).
        """
        city_filter = sanitize_string(city, max_length=100) if city else None
        async with db_connection() as conn:
            rows = await conn.fetch(
                """
                SELECT store_id, store_name, address_line1, address_line2,
                       city, state, pincode, phone, opening_time, closing_time, is_24h
                FROM   stores
                WHERE  is_active = TRUE
                  AND  ($1::text IS NULL OR LOWER(city) LIKE LOWER($1))
                ORDER  BY city, store_name
                """,
                f"%{city_filter}%" if city_filter else None,
            )
        data = [dict(r) for r in rows]
        return _json({"stores": data, "count": len(data)})

    @mcp.tool()
    async def get_store_inventory(store_id: str, category: str = "") -> str:
        """
        Get the current inventory snapshot for a specific store.

        Args:
            store_id: Unique store identifier.
            category: Optional category filter.
        """
        store_id = sanitize_id(store_id)
        params = {"category": sanitize_string(category, max_length=100)} if category else None
        result = await api_get(f"/stores/{store_id}/inventory", params=params)
        return _json(result)

    @mcp.tool()
    async def get_sales_report(store_id: str, period: str = "daily", date: str = "") -> str:
        """
        Generate a sales report for a store.

        Args:
            store_id: Store to report on.
            period: Aggregation period — daily, weekly, or monthly.
            date: Reference date in YYYY-MM-DD format (defaults to today).
        """
        store_id = sanitize_id(store_id)
        period = sanitize_string(period, max_length=10).lower()
        date = sanitize_string(date, max_length=10)

        if period not in {"daily", "weekly", "monthly"}:
            return _json({"error": "period must be 'daily', 'weekly', or 'monthly'"})

        trunc_map = {"daily": "day", "weekly": "week", "monthly": "month"}
        trunc = trunc_map[period]
        reference_date = f"'{date}'::date" if date else "CURRENT_DATE"

        async with db_connection() as conn:
            summary = await conn.fetchrow(
                f"""
                SELECT COUNT(*)                         AS total_transactions,
                       SUM(de.quantity)                 AS total_units,
                       SUM(de.quantity * m.unit_price)  AS total_revenue
                FROM   dispensing_events de
                JOIN   medicines m USING (medicine_id)
                WHERE  de.store_id = $1
                  AND  DATE_TRUNC('{trunc}', de.dispensed_at)
                         = DATE_TRUNC('{trunc}', {reference_date})
                """,
                store_id,
            )
            top_medicines = await conn.fetch(
                f"""
                SELECT m.medicine_id, m.name,
                       SUM(de.quantity)                AS units_sold,
                       SUM(de.quantity * m.unit_price) AS revenue
                FROM   dispensing_events de
                JOIN   medicines m USING (medicine_id)
                WHERE  de.store_id = $1
                  AND  DATE_TRUNC('{trunc}', de.dispensed_at)
                         = DATE_TRUNC('{trunc}', {reference_date})
                GROUP  BY m.medicine_id, m.name
                ORDER  BY units_sold DESC
                LIMIT  10
                """,
                store_id,
            )

        return _json(
            {
                "store_id": store_id,
                "period": period,
                "summary": dict(summary) if summary else {},
                "top_medicines": [dict(r) for r in top_medicines],
            }
        )

    @mcp.tool()
    async def get_staff_details(pharmacist_id: str) -> str:
        """
        Retrieve details for a pharmacist or store staff member.

        Args:
            pharmacist_id: Unique staff identifier.
        """
        pharmacist_id = sanitize_id(pharmacist_id)
        async with db_connection() as conn:
            row = await conn.fetchrow(
                """
                SELECT staff_id, full_name, role, registration_number,
                       store_id, is_active, joined_date
                FROM   staff
                WHERE  staff_id = $1
                """,
                pharmacist_id,
            )
        if row is None:
            return _json({"error": f"Staff member '{pharmacist_id}' not found"})
        return _json(dict(row))

    @mcp.tool()
    async def get_system_health() -> str:
        """
        Check the health status of all connected backend systems.
        Returns connectivity status for Database, API Gateway, and Apollo App.
        """
        from apollo_mcp.connectors.database import health_check as db_health
        from apollo_mcp.connectors.api_gateway import health_check as gw_health

        db_ok = await db_health()
        gw_ok = await gw_health()
        app_ok = await get_apollo_client().health_check()

        return _json(
            {
                "overall": "healthy" if all([db_ok, gw_ok, app_ok]) else "degraded",
                "backends": {
                    "database": "ok" if db_ok else "error",
                    "api_gateway": "ok" if gw_ok else "error",
                    "apollo_app": "ok" if app_ok else "error",
                },
            }
        )


# Late import to avoid circular reference in get_system_health
from apollo_mcp.connectors.apollo_app import get_apollo_client  # noqa: E402
