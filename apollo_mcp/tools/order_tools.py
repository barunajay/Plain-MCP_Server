"""
Apollo Pharmacy MCP Tools - Orders, Billing & Invoicing
"""
from __future__ import annotations

import json
import logging
from typing import Any

from apollo_mcp.connectors.api_gateway import api_get, api_post
from apollo_mcp.connectors.apollo_app import get_apollo_client
from apollo_mcp.utils.sanitize import sanitize_id, sanitize_int, sanitize_string

log = logging.getLogger(__name__)


def _json(data: Any) -> str:
    return json.dumps(data, default=str, indent=2)


def _register(mcp):
    """Called from server.py to attach tools to the FastMCP instance."""

    @mcp.tool()
    async def create_order(
        patient_id: str,
        store_id: str,
        items: list,
        delivery_type: str = "pickup",
    ) -> str:
        """
        Place a new pharmacy order for a patient.

        Args:
            patient_id: The patient placing the order.
            store_id: Apollo store fulfilling the order.
            items: List of order items, each with keys medicine_id and quantity.
            delivery_type: pickup (default) or delivery.
        """
        patient_id = sanitize_id(patient_id)
        store_id = sanitize_id(store_id)
        delivery_type = sanitize_string(delivery_type, max_length=20).lower()

        if delivery_type not in {"pickup", "delivery"}:
            return _json({"error": "delivery_type must be 'pickup' or 'delivery'"})
        if not items or not isinstance(items, list):
            return _json({"error": "items must be a non-empty list"})

        sanitised_items = []
        for item in items:
            if not isinstance(item, dict) or "medicine_id" not in item or "quantity" not in item:
                return _json({"error": "Each item must have 'medicine_id' and 'quantity' keys"})
            sanitised_items.append(
                {
                    "medicine_id": sanitize_id(str(item["medicine_id"])),
                    "quantity": sanitize_int(int(item["quantity"]), min_val=1, max_val=999),
                }
            )

        client = get_apollo_client()
        result = await client.post(
            "/orders",
            {
                "patient_id": patient_id,
                "store_id": store_id,
                "items": sanitised_items,
                "delivery_type": delivery_type,
            },
        )
        return _json(result)

    @mcp.tool()
    async def get_order_status(order_id: str) -> str:
        """
        Retrieve the current status and details of a pharmacy order.

        Args:
            order_id: Unique order identifier.
        """
        order_id = sanitize_id(order_id)
        client = get_apollo_client()
        result = await client.get(f"/orders/{order_id}")
        return _json(result)

    @mcp.tool()
    async def list_patient_orders(patient_id: str, limit: int = 10) -> str:
        """
        List recent orders for a patient, newest first.

        Args:
            patient_id: Patient identifier.
            limit: Maximum number of orders to return (default 10, max 50).
        """
        patient_id = sanitize_id(patient_id)
        limit = sanitize_int(limit, min_val=1, max_val=50)
        client = get_apollo_client()
        result = await client.get(f"/patients/{patient_id}/orders", params={"limit": limit})
        return _json(result)

    @mcp.tool()
    async def generate_invoice(order_id: str) -> str:
        """
        Generate and retrieve an invoice for a completed order.
        Returns line items, totals, GST breakdown, and a PDF download URL.

        Args:
            order_id: Unique order identifier.
        """
        order_id = sanitize_id(order_id)
        result = await api_post("/billing/invoices", {"order_id": order_id})
        return _json(result)

    @mcp.tool()
    async def get_invoice(invoice_id: str) -> str:
        """
        Retrieve an existing invoice by its ID.

        Args:
            invoice_id: Unique invoice identifier.
        """
        invoice_id = sanitize_id(invoice_id)
        result = await api_get(f"/billing/invoices/{invoice_id}")
        return _json(result)

    @mcp.tool()
    async def cancel_order(order_id: str, reason: str = "") -> str:
        """
        Cancel an unfulfilled pharmacy order.
        Only orders with status pending or processing can be cancelled.

        Args:
            order_id: Unique order identifier.
            reason: Optional cancellation reason (recorded for audit trail).
        """
        order_id = sanitize_id(order_id)
        reason = sanitize_string(reason, max_length=500)
        client = get_apollo_client()
        result = await client.put(f"/orders/{order_id}/cancel", {"reason": reason})
        return _json(result)
