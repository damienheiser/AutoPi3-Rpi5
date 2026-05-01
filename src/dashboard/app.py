"""
BMW i3 live dashboard — FastAPI + WebSocket.

Serves a web UI on :8080 showing live decoded signals from the CAN
decoder service. Signals are pushed via WebSocket every second.

Access: http://<pi-hostname>:8080
"""

import asyncio
import json
import logging
import os
import time
from pathlib import Path
from typing import Set

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

log = logging.getLogger("dashboard")

STATE_FILE = "/run/i3autopi/signals.json"

app = FastAPI(title="i3AutoPi Dashboard", version="1.0.0")

# Mount static assets if they exist
_static = Path(__file__).parent / "static"
if _static.exists():
    app.mount("/static", StaticFiles(directory=str(_static)), name="static")


# ── WebSocket connection manager ─────────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self._active: Set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._active.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._active.discard(ws)

    async def broadcast(self, data: str) -> None:
        dead = set()
        for ws in list(self._active):
            try:
                await ws.send_text(data)
            except Exception:
                dead.add(ws)
        self._active -= dead


manager = ConnectionManager()


# ── Background task: read state file and push to clients ─────────────────────

async def _push_signals() -> None:
    last_mtime = 0.0
    while True:
        await asyncio.sleep(0.5)
        try:
            mtime = os.path.getmtime(STATE_FILE)
            if mtime <= last_mtime:
                continue
            last_mtime = mtime
            with open(STATE_FILE) as f:
                data = f.read()
            await manager.broadcast(data)
        except FileNotFoundError:
            # Decoder not running yet — send empty heartbeat
            await manager.broadcast(json.dumps({"_ts": time.time(), "_status": "waiting"}))
        except Exception as ex:
            log.warning(f"State push error: {ex}")


@app.on_event("startup")
async def startup() -> None:
    asyncio.create_task(_push_signals())


# ── HTTP routes ───────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    return HTMLResponse(content=_DASHBOARD_HTML)


@app.get("/api/signals")
async def get_signals() -> dict:
    """REST endpoint — snapshot of current decoded signals."""
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"_status": "no data", "_ts": time.time()}


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "ts": time.time()}


# ── WebSocket endpoint ────────────────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await manager.connect(ws)
    try:
        while True:
            await ws.receive_text()  # keep connection alive (client pings)
    except WebSocketDisconnect:
        manager.disconnect(ws)


# ── Embedded dashboard HTML ───────────────────────────────────────────────────

_DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>BMW i3 · AutoPi Dashboard</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #0d0d0d; color: #e0e0e0; font-family: 'Segoe UI', sans-serif; }
  header { background: #1a1a2e; padding: 16px 24px; display: flex;
           align-items: center; gap: 12px; border-bottom: 1px solid #2a2a4a; }
  header h1 { font-size: 1.4rem; color: #7eb8f7; }
  #status { margin-left: auto; font-size: 0.8rem; color: #888; }
  #status.ok { color: #4caf50; }
  main { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
         gap: 16px; padding: 24px; }
  .card { background: #1a1a2e; border: 1px solid #2a2a4a; border-radius: 10px;
          padding: 18px; transition: border-color .3s; }
  .card.updated { border-color: #7eb8f7; }
  .card .label { font-size: 0.72rem; color: #7eb8f7; text-transform: uppercase;
                 letter-spacing: .05em; margin-bottom: 6px; }
  .card .value { font-size: 2rem; font-weight: 700; color: #fff; }
  .card .unit  { font-size: 0.78rem; color: #888; margin-top: 2px; }
  .card.warn .value { color: #ff9800; }
  .card.alert .value { color: #f44336; }
  #raw { position: fixed; bottom: 0; width: 100%; background: #111;
         border-top: 1px solid #2a2a4a; padding: 8px 24px;
         font-family: monospace; font-size: 0.7rem; color: #555;
         white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
</style>
</head>
<body>
<header>
  <h1>BMW i3 · AutoPi Dashboard</h1>
  <span id="status">connecting…</span>
</header>
<main id="grid"></main>
<div id="raw"></div>
<script>
const SIGNAL_META = {
  'SME_01.SOC_Display':    { label: 'State of Charge',  unit: '%',   warn: 20, alert: 10 },
  'SME_02.SOH':            { label: 'State of Health',  unit: '%',   warn: 70 },
  'SME_02.BattTemp_Max':   { label: 'Batt Temp Max',    unit: '°C',  warn: 40, alert: 50 },
  'SME_02.BattTemp_Min':   { label: 'Batt Temp Min',    unit: '°C' },
  'SME_02.BattVoltage':    { label: 'Pack Voltage',     unit: 'V' },
  'SME_03.PackCurrent':    { label: 'Pack Current',     unit: 'A' },
  'SME_03.PackPower':      { label: 'Pack Power',       unit: 'kW' },
  'LIM_01.ChargeState':    { label: 'Charge State',     unit: '' },
  'LIM_01.ChargeAmps':     { label: 'Charge Current',   unit: 'A' },
  'LIM_01.ChargeVolts':    { label: 'Charge Voltage',   unit: 'V' },
  'EME_Status.MotorSpeed': { label: 'Motor Speed',      unit: 'rpm' },
  'EME_Status.MotorTorque':{ label: 'Motor Torque',     unit: 'Nm' },
  'DSC_01.VehicleSpeed':   { label: 'Speed',            unit: 'km/h' },
  'DSC_01.Odometer':       { label: 'Odometer',         unit: 'km' },
  'KOMBI_Range.ElecRange': { label: 'Electric Range',   unit: 'km',  warn: 30, alert: 15 },
  'IHKA_01.CabinTemp_Act': { label: 'Cabin Temp',       unit: '°C' },
  'KOMBI_12V.AuxBatt_V':   { label: '12V Battery',      unit: 'V',   warn: 11.8, alert: 11.5 },
  'OBD.VehicleSpeed':      { label: 'OBD Speed',        unit: 'km/h' },
  'OBD.VIN':               { label: 'VIN',              unit: '' },
};

const cards = {};
const grid  = document.getElementById('grid');
const statusEl = document.getElementById('status');
const rawEl    = document.getElementById('raw');

function ensureCard(key) {
  if (cards[key]) return;
  const meta = SIGNAL_META[key] || { label: key, unit: '' };
  const div  = document.createElement('div');
  div.className = 'card';
  div.id = 'card-' + key.replace(/[^a-zA-Z0-9]/g, '_');
  div.innerHTML = `
    <div class="label">${meta.label}</div>
    <div class="value">—</div>
    <div class="unit">${meta.unit}</div>`;
  grid.appendChild(div);
  cards[key] = { el: div, meta };
}

function updateCard(key, val) {
  ensureCard(key);
  const { el, meta } = cards[key];
  const valEl = el.querySelector('.value');
  const display = typeof val === 'number' ? val.toFixed(val >= 100 ? 0 : 1) : String(val);
  if (valEl.textContent === display) return;
  valEl.textContent = display;
  el.classList.remove('warn','alert','updated');
  if (meta.alert !== undefined && val <= meta.alert) el.classList.add('alert');
  else if (meta.warn !== undefined && val <= meta.warn) el.classList.add('warn');
  void el.offsetWidth;
  el.classList.add('updated');
  setTimeout(() => el.classList.remove('updated'), 800);
}

let ws;
function connect() {
  ws = new WebSocket('ws://' + location.host + '/ws');
  ws.onopen = () => {
    statusEl.textContent = '● live';
    statusEl.className = 'ok';
  };
  ws.onmessage = (ev) => {
    const data = JSON.parse(ev.data);
    rawEl.textContent = ev.data.slice(0, 200);
    for (const [k, v] of Object.entries(data)) {
      if (k.startsWith('_')) continue;
      updateCard(k, v);
    }
  };
  ws.onclose = () => {
    statusEl.textContent = '● disconnected';
    statusEl.className = '';
    setTimeout(connect, 3000);
  };
  // Keepalive
  setInterval(() => { if (ws.readyState === 1) ws.send('ping'); }, 15000);
}
connect();
</script>
</body>
</html>
"""
