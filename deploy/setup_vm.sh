#!/usr/bin/env bash
# =============================================================================
# Apollo Pharmacy MCP Server — Azure VM Bootstrap Script
# =============================================================================
# OS:      Ubuntu 22.04 LTS (recommended SKU: Standard_B2s or Standard_D2s_v3)
# Run as:  sudo bash setup_vm.sh
# Idempotent: safe to run multiple times.
# =============================================================================

set -euo pipefail

APP_DIR=/opt/apollo-mcp-server
APP_USER=apollo-mcp
PYTHON_BIN=python3.11
SECRETS_DIR=/etc/apollo-mcp
LOG_DIR=/var/log/apollo-mcp

# Colour helpers
GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; exit 1; }

# ---------------------------------------------------------------------------
# 1. System packages
# ---------------------------------------------------------------------------
info "Updating system packages..."
apt-get update -q
apt-get install -y \
    python3.11 \
    python3.11-venv \
    python3-pip \
    libpq-dev \
    build-essential \
    curl \
    jq \
    unzip

# ODBC Driver for Azure SQL (uncomment if using Azure SQL instead of PostgreSQL)
# curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg
# echo "deb [arch=amd64,arm64,armhf signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/ubuntu/22.04/prod jammy main" > /etc/apt/sources.list.d/mssql-release.list
# ACCEPT_EULA=Y apt-get install -y msodbcsql18 unixodbc-dev

info "System packages installed."

# ---------------------------------------------------------------------------
# 2. Dedicated non-login service account
# ---------------------------------------------------------------------------
if id "$APP_USER" &>/dev/null; then
    info "Service account '$APP_USER' already exists."
else
    info "Creating service account '$APP_USER'..."
    useradd --system \
            --no-create-home \
            --shell /usr/sbin/nologin \
            "$APP_USER"
fi

# ---------------------------------------------------------------------------
# 3. Application directory
# ---------------------------------------------------------------------------
info "Setting up application directory at $APP_DIR..."
mkdir -p "$APP_DIR"
chown "$APP_USER":"$APP_USER" "$APP_DIR"

# ---------------------------------------------------------------------------
# 4. Copy application code (when running from the repo checkout)
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && cd .. && pwd)"
info "Copying application code from $SCRIPT_DIR to $APP_DIR..."
rsync -a --exclude='.venv' --exclude='__pycache__' --exclude='.git' \
    "$SCRIPT_DIR/" "$APP_DIR/"
chown -R "$APP_USER":"$APP_USER" "$APP_DIR"

# ---------------------------------------------------------------------------
# 5. Python virtual environment and dependencies
# ---------------------------------------------------------------------------
info "Creating Python virtual environment..."
if [ ! -d "$APP_DIR/.venv" ]; then
    sudo -u "$APP_USER" "$PYTHON_BIN" -m venv "$APP_DIR/.venv"
fi

info "Installing production dependencies..."
sudo -u "$APP_USER" "$APP_DIR/.venv/bin/pip" install \
    --no-cache-dir \
    --quiet \
    -r "$APP_DIR/requirements.txt"

sudo -u "$APP_USER" "$APP_DIR/.venv/bin/pip" install \
    --no-cache-dir \
    --quiet \
    -e "$APP_DIR"

info "Python dependencies installed."

# ---------------------------------------------------------------------------
# 6. Secrets directory
# ---------------------------------------------------------------------------
info "Setting up secrets directory at $SECRETS_DIR..."
mkdir -p "$SECRETS_DIR"
chown root:"$APP_USER" "$SECRETS_DIR"
chmod 750 "$SECRETS_DIR"

# Create a placeholder env file if it doesn't exist
if [ ! -f "$SECRETS_DIR/production.env" ]; then
    warn "No production.env found. Creating placeholder — FILL THIS IN before starting the service!"
    cat > "$SECRETS_DIR/production.env" << 'EOF'
# Apollo Pharmacy MCP Server — Production Secrets
# This file is read by systemd EnvironmentFile.
# Permissions: chmod 600, chown root:apollo-mcp

DB_HOST=REPLACE_ME
DB_PORT=5432
DB_NAME=apollo_pharmacy
DB_USER=apollo_mcp_user
DB_PASSWORD=REPLACE_ME
DB_SSL_MODE=require

API_GW_BASE_URL=REPLACE_ME
API_GW_API_KEY=REPLACE_ME

APOLLO_APP_BASE_URL=REPLACE_ME
APOLLO_APP_CLIENT_ID=REPLACE_ME
APOLLO_APP_CLIENT_SECRET=REPLACE_ME
APOLLO_APP_TOKEN_URL=REPLACE_ME

SERVER_LOG_LEVEL=INFO
SERVER_LOG_FORMAT=json
EOF
    chmod 640 "$SECRETS_DIR/production.env"
    chown root:"$APP_USER" "$SECRETS_DIR/production.env"
fi

# ---------------------------------------------------------------------------
# 7. Log directory
# ---------------------------------------------------------------------------
info "Setting up log directory at $LOG_DIR..."
mkdir -p "$LOG_DIR"
chown "$APP_USER":"$APP_USER" "$LOG_DIR"
chmod 755 "$LOG_DIR"

# ---------------------------------------------------------------------------
# 8. systemd service
# ---------------------------------------------------------------------------
info "Installing systemd service..."
cp "$APP_DIR/deploy/apollo-mcp-server.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable apollo-mcp-server

# ---------------------------------------------------------------------------
# 9. Azure Monitor Agent (log forwarding to Log Analytics)
# ---------------------------------------------------------------------------
# Uncomment if Azure Monitor Agent is not pre-installed on the VM image:
# info "Installing Azure Monitor Agent..."
# wget -q https://raw.githubusercontent.com/Azure/azure-linux-extensions/master/AzureMonitorLinuxAgent/...
# The preferred method is to enable the AMA extension via Azure Portal / ARM template.

# ---------------------------------------------------------------------------
# 10. Firewall — restrict inbound (MCP over stdio does not need open ports)
# ---------------------------------------------------------------------------
# The MCP server communicates over stdio, so no inbound TCP port is needed.
# Ensure the Azure NSG on the VM's NIC blocks all inbound traffic except:
#   - SSH (port 22) from the bastion / jump box CIDR only
#   - Any internal health-probe rules

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
echo ""
info "=========================================="
info " Apollo Pharmacy MCP Server Setup Complete"
info "=========================================="
echo ""
warn "NEXT STEPS:"
warn "  1. Fill in $SECRETS_DIR/production.env with real credentials"
warn "     (or configure Azure Key Vault + Managed Identity to populate it)"
warn "  2. Start the service:  sudo systemctl start apollo-mcp-server"
warn "  3. Check status:       sudo systemctl status apollo-mcp-server"
warn "  4. View logs:          journalctl -u apollo-mcp-server -f"
echo ""
