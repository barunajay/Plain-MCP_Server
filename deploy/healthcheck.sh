#!/usr/bin/env bash
# =============================================================================
# Apollo Pharmacy MCP Server — Health Check Script
# =============================================================================
# Can be called by:
#   - Azure VM health extension
#   - A cron job:  */5 * * * * /opt/apollo-mcp-server/deploy/healthcheck.sh
#   - Azure Monitor custom log
#
# Exit codes:
#   0 — service is running
#   1 — service is stopped or failed
# =============================================================================

set -euo pipefail

SERVICE=apollo-mcp-server

if systemctl is-active --quiet "$SERVICE"; then
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) [OK] $SERVICE is running"
    exit 0
else
    STATUS=$(systemctl is-active "$SERVICE" || true)
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) [FAIL] $SERVICE status: $STATUS"
    # Optionally restart the service (systemd Restart=on-failure handles this,
    # but this script can be used as a belt-and-suspenders fallback):
    # systemctl restart "$SERVICE"
    exit 1
fi
