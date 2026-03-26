"""
Apollo Pharmacy MCP Tools - Pharmacy / Inventory / Dispensing
"""
from __future__ import annotations

import json
import logging
from typing import Any

from apollo_mcp.connectors.api_gateway import api_get, api_post
from apollo_mcp.connectors.database import db_connection
from apollo_mcp.utils.sanitize import sanitize_id, sanitize_int, sanitize_string

log = logging.getLogger(__name__)


def _json(data: Any) -> str:
    return json.dumps(data, default=str, indent=2)


def _register(mcp):
    """Called from server.py to attach tools to the FastMCP instance."""

    @mcp.tool()
    async def search_medicines(name: str, category: str = "") -> str:
        """
        Search medicines by name or category from the Apollo Pharmacy inventory.

        Args:
            name: Partial or full medicine name to search for.
            category: Optional category filter (e.g. Antibiotics, Analgesics).
        """
        name = sanitize_string(name, max_length=200)
        category = sanitize_string(category, max_length=100) if category else None

        async with db_connection() as conn:
            rows = await conn.fetch(
                """
                SELECT medicine_id, name, generic_name, category,
                       manufacturer, stock_qty, unit_price,
                       requires_prescription, expiry_date
                FROM   medicines
                WHERE  LOWER(name) LIKE $1
                  AND  ($2::text IS NULL OR LOWER(category) = LOWER($2))
                  AND  is_active = TRUE
                ORDER  BY name
                LIMIT  50
                """,
                f"%{name.lower()}%",
                category,
            )
        data = [dict(r) for r in rows]
        return _json({"medicines": data, "count": len(data)})

    @mcp.tool()
    async def get_medicine_stock(medicine_id: str, store_id: str = "") -> str:
        """
        Get real-time stock levels for a specific medicine.
        If store_id is given, returns stock for that store only.

        Args:
            medicine_id: Unique medicine identifier.
            store_id: Optional store identifier.
        """
        medicine_id = sanitize_id(medicine_id)
        params = {"store_id": sanitize_id(store_id)} if store_id else None
        result = await api_get(f"/inventory/medicines/{medicine_id}/stock", params=params)
        return _json(result)

    @mcp.tool()
    async def verify_prescription(prescription_id: str, patient_id: str) -> str:
        """
        Verify that a prescription is valid and authorised for dispensing.

        Args:
            prescription_id: Unique prescription identifier.
            patient_id: Patient identifier to validate ownership.
        """
        prescription_id = sanitize_id(prescription_id)
        patient_id = sanitize_id(patient_id)
        result = await api_post(
            "/prescriptions/verify",
            {"prescription_id": prescription_id, "patient_id": patient_id},
        )
        return _json(result)

    @mcp.tool()
    async def dispense_medicine(
        prescription_id: str,
        medicine_id: str,
        quantity: int,
        pharmacist_id: str,
    ) -> str:
        """
        Record a medicine dispensing event.
        Atomically deducts stock and creates a dispensing record.
        Also notifies the API Gateway for billing and EHR updates.

        Args:
            prescription_id: The authorised prescription being fulfilled.
            medicine_id: Medicine being dispensed.
            quantity: Number of units to dispense (must be > 0).
            pharmacist_id: ID of the pharmacist performing the dispensing.
        """
        prescription_id = sanitize_id(prescription_id)
        medicine_id = sanitize_id(medicine_id)
        pharmacist_id = sanitize_id(pharmacist_id)
        quantity = sanitize_int(quantity, min_val=1, max_val=10_000)

        async with db_connection() as conn:
            async with conn.transaction():
                updated = await conn.fetchval(
                    """
                    UPDATE medicines
                    SET    stock_qty    = stock_qty - $1,
                           last_updated = NOW()
                    WHERE  medicine_id  = $2
                      AND  stock_qty   >= $1
                    RETURNING stock_qty
                    """,
                    quantity,
                    medicine_id,
                )
                if updated is None:
                    return _json(
                        {"success": False, "error": "Insufficient stock or medicine not found"}
                    )

                row = await conn.fetchrow(
                    """
                    INSERT INTO dispensing_events
                        (prescription_id, medicine_id, quantity, pharmacist_id)
                    VALUES ($1, $2, $3, $4)
                    RETURNING event_id, dispensed_at
                    """,
                    prescription_id,
                    medicine_id,
                    quantity,
                    pharmacist_id,
                )

        event = dict(row)
        try:
            await api_post(
                "/dispensing/notify",
                {
                    "event_id": str(event["event_id"]),
                    "prescription_id": prescription_id,
                    "medicine_id": medicine_id,
                    "quantity": quantity,
                    "pharmacist_id": pharmacist_id,
                },
            )
        except Exception as e:
            log.warning("Dispensing notification failed (non-fatal): %s", e)

        return _json(
            {"success": True, "event_id": str(event["event_id"]), "dispensed_at": event["dispensed_at"]}
        )

    @mcp.tool()
    async def get_low_stock_medicines(threshold: int = 10) -> str:
        """
        Retrieve medicines running low on stock.

        Args:
            threshold: Stock quantity at or below which a medicine is flagged (default 10).
        """
        threshold = sanitize_int(threshold, min_val=0, max_val=10_000)
        async with db_connection() as conn:
            rows = await conn.fetch(
                """
                SELECT medicine_id, name, category, stock_qty, unit_price, manufacturer
                FROM   medicines
                WHERE  stock_qty <= $1 AND is_active = TRUE
                ORDER  BY stock_qty ASC
                LIMIT  100
                """,
                threshold,
            )
        data = [dict(r) for r in rows]
        return _json({"low_stock_medicines": data, "count": len(data), "threshold": threshold})
