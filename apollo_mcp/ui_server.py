"""
Apollo Pharmacy MCP — Tool Explorer UI
Serves a browser-based dashboard at http://localhost:8000
that lists all available MCP tools with their descriptions and schemas.
"""
from __future__ import annotations

import asyncio
import os
import sys

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

# ---------------------------------------------------------------------------
# Patch env so settings load without real backends
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from apollo_mcp.config import get_settings  # noqa: E402
from mcp.server.fastmcp import FastMCP      # noqa: E402

# ---------------------------------------------------------------------------
# Collect tool metadata from the registry (no DB connection needed)
# ---------------------------------------------------------------------------
_mcp = FastMCP("apollo-pharmacy-mcp")

from apollo_mcp.tools.registry import register_all_tools  # noqa: E402
register_all_tools(_mcp)


async def _get_tools() -> list[dict]:
    raw = await _mcp.list_tools()
    tools = []
    for t in raw:
        schema = t.inputSchema if hasattr(t, "inputSchema") else {}
        props  = schema.get("properties", {}) if isinstance(schema, dict) else {}
        req    = schema.get("required", [])    if isinstance(schema, dict) else []

        params = []
        for pname, pdef in props.items():
            params.append({
                "name":     pname,
                "type":     pdef.get("type", "any"),
                "required": pname in req,
                "default":  pdef.get("default", None),
                "title":    pdef.get("title", pname),
            })

        tools.append({
            "name":        t.name,
            "description": (t.description or "").strip(),
            "parameters":  params,
            "group":       _group(t.name),
            "backends":    _backends(t.name),
        })
    return tools


def _group(name: str) -> str:
    if name in {"search_medicines","get_medicine_stock","verify_prescription",
                "dispense_medicine","get_low_stock_medicines"}:
        return "Pharmacy"
    if name in {"get_patient_profile","get_patient_prescriptions",
                "get_patient_medical_history","search_patients"}:
        return "Patients"
    if name in {"create_order","get_order_status","list_patient_orders",
                "generate_invoice","get_invoice","cancel_order"}:
        return "Orders"
    return "Admin"


def _backends(name: str) -> list[str]:
    db  = {"search_medicines","dispense_medicine","get_low_stock_medicines",
           "get_patient_profile","get_patient_prescriptions","search_patients",
           "list_stores","get_sales_report","get_staff_details"}
    gw  = {"get_medicine_stock","verify_prescription","get_store_inventory",
           "generate_invoice","get_invoice"}
    app = {"get_patient_medical_history","create_order","get_order_status",
           "list_patient_orders","cancel_order"}
    result = []
    if name in db:  result.append("Database")
    if name in gw:  result.append("API Gateway")
    if name in app: result.append("Apollo App")
    if not result:  result = ["Database", "API Gateway", "Apollo App"]
    return result


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(title="Apollo Pharmacy MCP Tool Explorer", docs_url=None, redoc_url=None)


@app.get("/api/tools")
async def api_tools():
    return JSONResponse(await _get_tools())


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse(HTML)


# ---------------------------------------------------------------------------
# HTML — self-contained, no external CDN dependencies
# ---------------------------------------------------------------------------
HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Apollo Pharmacy — MCP Tool Explorer</title>
<style>
  :root {
    --primary: #0a4d8c;
    --primary-light: #1a6fc4;
    --accent: #e8531a;
    --bg: #f4f6fb;
    --card: #ffffff;
    --text: #1a202c;
    --muted: #64748b;
    --border: #e2e8f0;
    --db:  #0a4d8c;
    --gw:  #7c3aed;
    --app: #0891b2;
    --badge-pharmacy: #d1fae5; --badge-pharmacy-text: #065f46;
    --badge-patients: #dbeafe; --badge-patients-text: #1e40af;
    --badge-orders:   #fef3c7; --badge-orders-text:   #92400e;
    --badge-admin:    #fce7f3; --badge-admin-text:    #9d174d;
    --radius: 12px;
    --shadow: 0 2px 12px rgba(0,0,0,.08);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
         background: var(--bg); color: var(--text); min-height: 100vh; }

  /* Header */
  header {
    background: linear-gradient(135deg, var(--primary) 0%, var(--primary-light) 100%);
    color: #fff; padding: 0 32px;
    display: flex; align-items: center; gap: 16px; height: 64px;
    box-shadow: 0 2px 8px rgba(0,0,0,.2); position: sticky; top: 0; z-index: 100;
  }
  header .logo { font-size: 22px; font-weight: 700; letter-spacing: -.5px; }
  header .logo span { color: #f97316; }
  header .subtitle { font-size: 13px; opacity: .75; margin-top: 2px; }
  header .spacer { flex: 1; }
  header .pill {
    background: rgba(255,255,255,.15); border-radius: 20px;
    padding: 4px 14px; font-size: 13px; font-weight: 500;
  }
  #tool-count { font-weight: 700; }

  /* Controls */
  .controls {
    padding: 24px 32px 0; display: flex; gap: 12px; flex-wrap: wrap;
    align-items: center;
  }
  .search-wrap { position: relative; flex: 1; min-width: 220px; max-width: 400px; }
  .search-wrap input {
    width: 100%; padding: 10px 16px 10px 40px;
    border: 1px solid var(--border); border-radius: 8px;
    font-size: 14px; background: var(--card);
    outline: none; transition: border-color .2s;
  }
  .search-wrap input:focus { border-color: var(--primary-light); }
  .search-wrap .icon {
    position: absolute; left: 12px; top: 50%; transform: translateY(-50%);
    color: var(--muted); font-size: 15px; pointer-events: none;
  }
  .filter-btns { display: flex; gap: 8px; flex-wrap: wrap; }
  .filter-btn {
    padding: 8px 16px; border-radius: 8px; border: 1px solid var(--border);
    background: var(--card); cursor: pointer; font-size: 13px; font-weight: 500;
    color: var(--muted); transition: all .15s;
  }
  .filter-btn:hover  { border-color: var(--primary-light); color: var(--primary); }
  .filter-btn.active { background: var(--primary); color: #fff; border-color: var(--primary); }

  /* Stats bar */
  .stats {
    padding: 16px 32px; display: flex; gap: 24px; flex-wrap: wrap;
  }
  .stat-card {
    background: var(--card); border-radius: 10px; padding: 12px 20px;
    border: 1px solid var(--border); display: flex; align-items: center; gap: 12px;
    min-width: 150px;
  }
  .stat-card .icon { font-size: 24px; }
  .stat-card .label { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .5px; }
  .stat-card .value { font-size: 22px; font-weight: 700; color: var(--primary); line-height: 1; }

  /* Grid */
  .grid {
    padding: 8px 32px 40px;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
    gap: 16px;
  }

  /* Tool card */
  .card {
    background: var(--card); border-radius: var(--radius);
    border: 1px solid var(--border); box-shadow: var(--shadow);
    display: flex; flex-direction: column;
    transition: transform .15s, box-shadow .15s;
    overflow: hidden;
  }
  .card:hover { transform: translateY(-2px); box-shadow: 0 6px 24px rgba(0,0,0,.12); }

  .card-header {
    padding: 16px 20px 12px;
    border-bottom: 1px solid var(--border);
    display: flex; align-items: flex-start; gap: 12px;
  }
  .card-icon {
    width: 40px; height: 40px; border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    font-size: 18px; flex-shrink: 0;
  }
  .card-icon.Pharmacy { background: #d1fae5; }
  .card-icon.Patients { background: #dbeafe; }
  .card-icon.Orders   { background: #fef3c7; }
  .card-icon.Admin    { background: #fce7f3; }

  .card-title { flex: 1; }
  .card-title h3 {
    font-size: 14px; font-weight: 600; color: var(--text);
    font-family: 'Consolas', 'Courier New', monospace;
  }
  .group-badge {
    display: inline-block; font-size: 10px; font-weight: 600;
    padding: 2px 8px; border-radius: 20px; margin-top: 4px;
    text-transform: uppercase; letter-spacing: .5px;
  }
  .group-badge.Pharmacy { background: var(--badge-pharmacy); color: var(--badge-pharmacy-text); }
  .group-badge.Patients { background: var(--badge-patients); color: var(--badge-patients-text); }
  .group-badge.Orders   { background: var(--badge-orders);   color: var(--badge-orders-text); }
  .group-badge.Admin    { background: var(--badge-admin);     color: var(--badge-admin-text); }

  .card-body { padding: 14px 20px; flex: 1; }
  .card-body p { font-size: 13px; color: var(--muted); line-height: 1.55; }

  /* Parameters */
  .params-section { padding: 0 20px 14px; }
  .params-title { font-size: 11px; font-weight: 600; color: var(--muted);
                  text-transform: uppercase; letter-spacing: .5px; margin-bottom: 8px; }
  .param-row {
    display: flex; align-items: baseline; gap: 8px;
    padding: 5px 0; border-bottom: 1px solid var(--border); font-size: 12px;
  }
  .param-row:last-child { border-bottom: none; }
  .param-name { font-family: 'Consolas', monospace; font-weight: 600;
                color: var(--primary); min-width: 120px; }
  .param-type { color: #7c3aed; font-family: 'Consolas', monospace; font-size: 11px; }
  .param-req  { font-size: 10px; color: #dc2626; font-weight: 700; margin-left: auto; }
  .param-opt  { font-size: 10px; color: var(--muted); margin-left: auto; }

  /* Backend badges */
  .card-footer {
    padding: 10px 20px 14px;
    display: flex; gap: 6px; flex-wrap: wrap;
  }
  .backend-badge {
    font-size: 10px; font-weight: 600; padding: 3px 10px;
    border-radius: 20px; letter-spacing: .3px;
  }
  .backend-badge.Database    { background: #dbeafe; color: #1e40af; }
  .backend-badge.ApiGateway  { background: #ede9fe; color: #5b21b6; }
  .backend-badge.ApolloApp   { background: #cffafe; color: #0e7490; }

  /* No results */
  .empty { grid-column: 1/-1; text-align: center; padding: 60px 0; color: var(--muted); }
  .empty .icon { font-size: 48px; display: block; margin-bottom: 12px; }

  /* Loading */
  .loading { text-align: center; padding: 80px; color: var(--muted); }
  .spinner {
    width: 36px; height: 36px; border: 3px solid var(--border);
    border-top-color: var(--primary); border-radius: 50%;
    animation: spin .8s linear infinite; margin: 0 auto 16px;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body>

<header>
  <div>
    <div class="logo">Apollo <span>Pharmacy</span></div>
    <div class="subtitle">MCP Server</div>
  </div>
  <div class="spacer"></div>
  <div class="pill"><span id="tool-count">—</span> Tools Available</div>
</header>

<div class="controls">
  <div class="search-wrap">
    <span class="icon">🔍</span>
    <input type="text" id="search" placeholder="Search tools…" oninput="render()"/>
  </div>
  <div class="filter-btns">
    <button class="filter-btn active" onclick="setFilter('All')">All</button>
    <button class="filter-btn" onclick="setFilter('Pharmacy')">💊 Pharmacy</button>
    <button class="filter-btn" onclick="setFilter('Patients')">🏥 Patients</button>
    <button class="filter-btn" onclick="setFilter('Orders')">📦 Orders</button>
    <button class="filter-btn" onclick="setFilter('Admin')">⚙️ Admin</button>
  </div>
</div>

<div class="stats" id="stats"></div>
<div class="grid" id="grid"><div class="loading"><div class="spinner"></div>Loading tools…</div></div>

<script>
let allTools = [];
let activeFilter = 'All';

const GROUP_ICONS = { Pharmacy:'💊', Patients:'🏥', Orders:'📦', Admin:'⚙️' };

async function load() {
  const resp = await fetch('/api/tools');
  allTools = await resp.json();
  document.getElementById('tool-count').textContent = allTools.length;
  renderStats();
  render();
}

function renderStats() {
  const groups = {};
  const backends = {};
  allTools.forEach(t => {
    groups[t.group] = (groups[t.group] || 0) + 1;
    t.backends.forEach(b => backends[b] = (backends[b] || 0) + 1);
  });

  const items = [
    { icon:'🔧', label:'Total Tools',  value: allTools.length },
    { icon:'💊', label:'Pharmacy',     value: groups['Pharmacy'] || 0 },
    { icon:'🏥', label:'Patients',     value: groups['Patients'] || 0 },
    { icon:'📦', label:'Orders',       value: groups['Orders']   || 0 },
    { icon:'⚙️', label:'Admin',        value: groups['Admin']    || 0 },
  ];

  document.getElementById('stats').innerHTML = items.map(s => `
    <div class="stat-card">
      <div class="icon">${s.icon}</div>
      <div><div class="label">${s.label}</div><div class="value">${s.value}</div></div>
    </div>`).join('');
}

function setFilter(f) {
  activeFilter = f;
  document.querySelectorAll('.filter-btn').forEach(b => {
    b.classList.toggle('active', b.textContent.replace(/^.*\\s/,'').trim() === f || b.textContent.trim() === f);
  });
  render();
}

function render() {
  const q = document.getElementById('search').value.toLowerCase();
  const filtered = allTools.filter(t => {
    const matchGroup = activeFilter === 'All' || t.group === activeFilter;
    const matchSearch = !q || t.name.toLowerCase().includes(q) ||
                        t.description.toLowerCase().includes(q) ||
                        t.parameters.some(p => p.name.toLowerCase().includes(q));
    return matchGroup && matchSearch;
  });

  const grid = document.getElementById('grid');
  if (!filtered.length) {
    grid.innerHTML = `<div class="empty"><span class="icon">🔍</span>No tools match your search.</div>`;
    return;
  }

  grid.innerHTML = filtered.map(t => {
    const paramRows = t.parameters.length ? `
      <div class="params-section">
        <div class="params-title">Parameters (${t.parameters.length})</div>
        ${t.parameters.map(p => `
          <div class="param-row">
            <span class="param-name">${p.name}</span>
            <span class="param-type">${p.type}</span>
            ${p.required
              ? '<span class="param-req">required</span>'
              : `<span class="param-opt">optional${p.default !== null && p.default !== undefined ? ' · default: ' + JSON.stringify(p.default) : ''}</span>`}
          </div>`).join('')}
      </div>` : `<div class="params-section"><div class="params-title">No parameters</div></div>`;

    const backendBadges = t.backends.map(b =>
      `<span class="backend-badge ${b.replace(' ','')}">${b}</span>`).join('');

    return `
      <div class="card">
        <div class="card-header">
          <div class="card-icon ${t.group}">${GROUP_ICONS[t.group]}</div>
          <div class="card-title">
            <h3>${t.name}</h3>
            <span class="group-badge ${t.group}">${t.group}</span>
          </div>
        </div>
        <div class="card-body"><p>${t.description || '<em>No description</em>'}</p></div>
        ${paramRows}
        <div class="card-footer">${backendBadges}</div>
      </div>`;
  }).join('');
}

load();
</script>
</body>
</html>"""


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
