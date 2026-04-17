"""
dashboard/app.py
FastAPI REST API + WebSocket dashboard untuk PI Bridge.
"""

import asyncio
import json
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from core.audit import AuditTrail
from core.logger import get_logger

logger = get_logger("api")

app = FastAPI(
    title="PI Bridge — Universal Industrial Gateway",
    description="Multi-protocol industrial data gateway to PI System",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global bridge reference — di-set dari main.py
_bridge = None
_audit = AuditTrail()


def set_bridge(bridge):
    global _bridge
    _bridge = bridge


# ─────────────────────────────────────────
# REST ENDPOINTS
# ─────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def root():
    """Simple HTML dashboard."""
    return """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>PI Bridge</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #0a0c0f; color: #e0e0e0; font-family: 'Courier New', monospace; padding: 20px; }
  h1 { color: #00e5a0; margin-bottom: 6px; font-size: 20px; }
  .sub { color: #555; font-size: 11px; letter-spacing: 2px; margin-bottom: 20px; }
  .status-bar { background: #111; border: 1px solid #222; border-radius: 8px;
                padding: 12px 16px; margin-bottom: 20px; display: flex; gap: 24px;
                flex-wrap: wrap; font-size: 12px; }
  .dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%;
         background: #00e5a0; box-shadow: 0 0 6px #00e5a0; margin-right: 6px; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th { background: #111; color: #555; padding: 8px 12px; text-align: left;
       border-bottom: 1px solid #222; letter-spacing: 1px; }
  td { padding: 8px 12px; border-bottom: 1px solid #1a1a1a; }
  tr:hover td { background: #111; }
  .good { color: #00e5a0; } .bad { color: #ff4757; } .uncertain { color: #f5a623; }
  .proto { background: #1a1a2e; color: #7c83fd; padding: 2px 8px;
           border-radius: 4px; font-size: 10px; }
</style>
</head>
<body>
<h1>⚡ PI Bridge</h1>
<div class="sub">UNIVERSAL INDUSTRIAL PROTOCOL GATEWAY — v1.0.0</div>

<div class="status-bar" id="status-bar">
  <span><span class="dot"></span>CONNECTING...</span>
</div>

<table>
  <thead>
    <tr>
      <th>PI TAG</th><th>VALUE</th><th>UNIT</th>
      <th>PROTOCOL</th><th>QUALITY</th><th>TIMESTAMP</th>
    </tr>
  </thead>
  <tbody id="tag-table"></tbody>
</table>

<script>
const ws = new WebSocket(`ws://${location.host}/ws/live`);

ws.onmessage = (e) => {
  const msg = JSON.parse(e.data);

  // Update status bar
  const s = msg.status;
  document.getElementById('status-bar').innerHTML = `
    <span><span class="dot"></span>CONNECTED</span>
    <span>MODE: <b style="color:#aaa">${(s.mode||'').toUpperCase()}</b></span>
    <span>TAGS: <b style="color:#aaa">${s.tags_count||0}</b></span>
    <span>RX: <b style="color:#aaa">${s.stats?.rx_total||0}</b></span>
    <span>WRITE OK: <b style="color:#00e5a0">${s.stats?.write_ok||0}</b></span>
    <span>ERRORS: <b style="color:#ff4757">${s.stats?.write_err||0}</b></span>
    <span>BUFFER: <b style="color:#f5a623">${s.stats?.buffer_pending||0}</b></span>
  `;

  // Update tag table
  const tags = msg.tags || {};
  const tbody = document.getElementById('tag-table');
  tbody.innerHTML = Object.values(tags).map(t => `
    <tr>
      <td>${t.pi_tag}</td>
      <td><b>${t.value !== null ? t.value.toFixed(2) : '—'}</b></td>
      <td style="color:#555">${t.unit}</td>
      <td><span class="proto">${t.protocol}</span></td>
      <td class="${t.quality}">${t.quality?.toUpperCase()}</td>
      <td style="color:#444">${t.timestamp ? t.timestamp.substring(11,19) : '—'}</td>
    </tr>
  `).join('');
};

ws.onerror = () => {
  document.getElementById('status-bar').innerHTML =
    '<span style="color:#ff4757">⚠ WebSocket error — is the server running?</span>';
};
</script>
</body>
</html>
"""


@app.get("/health")
async def health():
    """Health check endpoint untuk monitoring tools."""
    if not _bridge:
        return {"status": "starting"}

    status = _bridge.get_status()
    issues = []

    for conn_key, conn in status.get("connections", {}).items():
        if not conn["connected"]:
            issues.append(f"{conn_key} disconnected")

    pending = status["stats"].get("buffer_pending", 0)
    if pending > 1000:
        issues.append(f"Buffer backlog: {pending}")

    return {
        "status":        "degraded" if issues else "healthy",
        "issues":        issues,
        "mode":          status.get("mode"),
        "tags_count":    status.get("tags_count"),
        "rx_total":      status["stats"].get("rx_total"),
        "buffer_pending": pending,
        "ts":            datetime.utcnow().isoformat(),
    }


@app.get("/status")
async def get_status():
    """Detail status engine dan semua koneksi."""
    if not _bridge:
        raise HTTPException(503, "Bridge not ready")
    return _bridge.get_status()


@app.get("/tags")
async def get_all_tags():
    """Snapshot semua nilai tag saat ini."""
    if not _bridge:
        raise HTTPException(503, "Bridge not ready")
    return _bridge.get_all_values()


@app.get("/tags/{tag_id:path}")
async def get_tag(tag_id: str):
    """Nilai satu tag spesifik."""
    if not _bridge:
        raise HTTPException(503, "Bridge not ready")
    data = _bridge.get_all_values()
    # tag_id bisa pakai . atau / sebagai separator
    tag_id_normalized = tag_id.replace("/", ".")
    if tag_id_normalized not in data:
        raise HTTPException(404, f"Tag '{tag_id_normalized}' not found")
    return data[tag_id_normalized]


@app.post("/tags/write")
async def write_tag(payload: dict, request: Request):
    """
    Manual write value ke PI tag.
    Body: {"pi_tag": "PLANT_DEMO.Pump01.Speed", "value": 1500.0}
    """
    if not _bridge:
        raise HTTPException(503, "Bridge not ready")

    pi_tag = payload.get("pi_tag")
    value = payload.get("value")

    if not pi_tag or value is None:
        raise HTTPException(400, "pi_tag and value required")

    old_val = _bridge.get_all_values().get(pi_tag, {}).get("value")
    _bridge.writer.write(pi_tag, float(value))

    # Audit log
    _audit.log(
        user="api_user",
        action="manual_write",
        target=pi_tag,
        old_value=old_val,
        new_value=value,
        ip=request.client.host,
    )

    return {
        "status":  "written",
        "pi_tag":  pi_tag,
        "value":   value,
        "ts":      datetime.utcnow().isoformat(),
    }


@app.get("/history/{tag_id:path}")
async def get_history(tag_id: str, limit: int = 100):
    """Baca history dari mock archive (hanya di mock mode)."""
    if not _bridge:
        raise HTTPException(503, "Bridge not ready")

    tag_id = tag_id.replace("/", ".")
    history = _bridge.writer.get_history(tag_id, limit=limit)
    return {"pi_tag": tag_id, "count": len(history), "data": history}


@app.get("/audit")
async def get_audit(limit: int = 50):
    """Baca audit trail."""
    return _audit.get_recent(limit=limit)


# ─────────────────────────────────────────
# WEBSOCKET — REALTIME STREAM
# ─────────────────────────────────────────

@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket):
    """Stream semua tag values ke frontend setiap 1 detik."""
    await websocket.accept()
    logger.info("[WS] Client connected")
    try:
        while True:
            payload = {
                "tags":   _bridge.get_all_values() if _bridge else {},
                "status": _bridge.get_status() if _bridge else {},
                "ts":     datetime.utcnow().isoformat(),
            }
            await websocket.send_text(json.dumps(payload, default=str))
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        logger.info("[WS] Client disconnected")
    except Exception as e:
        logger.error(f"[WS] Error: {e}")
