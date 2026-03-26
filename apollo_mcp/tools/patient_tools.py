"""
Apollo Pharmacy MCP Tools - Patient Management
"""
from __future__ import annotations

import json
import logging
from typing import Any

from apollo_mcp.connectors.apollo_app import get_apollo_client
from apollo_mcp.connectors.database import db_connection
from apollo_mcp.utils.sanitize import sanitize_id, sanitize_string

log = logging.getLogger(__name__)


def _json(data: Any) -> str:
    return json.dumps(data, default=str, indent=2)


def _register(mcp):
    """Called from server.py to attach tools to the FastMCP instance."""

    @mcp.tool()
    async def get_patient_profile(patient_id: str) -> str:
        """
        Retrieve basic profile information for a patient.

        Args:
            patient_id: Unique patient identifier.
        """
        patient_id = sanitize_id(patient_id)
        async with db_connection() as conn:
            row = await conn.fetchrow(
                """
                SELECT patient_id, full_name, date_of_birth, gender,
                       blood_group, phone_number, email,
                       registered_store_id, created_at
                FROM   patients
                WHERE  patient_id = $1 AND is_active = TRUE
                """,
                patient_id,
            )
        if row is None:
            return _json({"error": f"Patient '{patient_id}' not found"})
        return _json(dict(row))

    @mcp.tool()
    async def get_patient_prescriptions(patient_id: str, status: str = "active") -> str:
        """
        Retrieve prescriptions for a patient.

        Args:
            patient_id: Unique patient identifier.
            status: Filter by prescription status: active, expired, dispensed, or all.
        """
        patient_id = sanitize_id(patient_id)
        status = sanitize_string(status, max_length=20).lower()

        valid_statuses = {"active", "expired", "dispensed", "all"}
        if status not in valid_statuses:
            return _json({"error": f"Invalid status '{status}'. Must be one of: {valid_statuses}"})

        status_filter = "" if status == "all" else "AND p.status = $2"
        params: list = [patient_id] if status == "all" else [patient_id, status]

        async with db_connection() as conn:
            rows = await conn.fetch(
                f"""
                SELECT p.prescription_id, p.doctor_name, p.hospital_name,
                       p.prescribed_date, p.expiry_date, p.status,
                       pi.medicine_id, pi.medicine_name, pi.dosage,
                       pi.quantity_prescribed, pi.quantity_dispensed
                FROM   prescriptions p
                JOIN   prescription_items pi USING (prescription_id)
                WHERE  p.patient_id = $1
                  {status_filter}
                ORDER  BY p.prescribed_date DESC
                LIMIT  50
                """,
                *params,
            )
        data = [dict(r) for r in rows]
        return _json({"prescriptions": data, "count": len(data)})

    @mcp.tool()
    async def get_patient_medical_history(patient_id: str) -> str:
        """
        Retrieve a patient's medication history from the internal Apollo application.
        Includes past dispensing records, allergies, and chronic condition flags.

        Args:
            patient_id: Unique patient identifier.
        """
        patient_id = sanitize_id(patient_id)
        client = get_apollo_client()
        result = await client.get(f"/patients/{patient_id}/medical-history")
        return _json(result)

    @mcp.tool()
    async def search_patients(query: str, search_by: str = "name") -> str:
        """
        Search for patients by name or phone number.

        Args:
            query: Search term (partial name or exact phone number).
            search_by: Field to search — name or phone.
        """
        query = sanitize_string(query, max_length=100)
        search_by = sanitize_string(search_by, max_length=20).lower()

        if search_by not in {"name", "phone"}:
            return _json({"error": "search_by must be 'name' or 'phone'"})

        async with db_connection() as conn:
            if search_by == "name":
                rows = await conn.fetch(
                    """
                    SELECT patient_id, full_name, date_of_birth, phone_number
                    FROM   patients
                    WHERE  LOWER(full_name) LIKE $1 AND is_active = TRUE
                    ORDER  BY full_name LIMIT 20
                    """,
                    f"%{query.lower()}%",
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT patient_id, full_name, date_of_birth, phone_number
                    FROM   patients
                    WHERE  phone_number = $1 AND is_active = TRUE
                    LIMIT  5
                    """,
                    query,
                )
        data = [dict(r) for r in rows]
        return _json({"patients": data, "count": len(data)})
