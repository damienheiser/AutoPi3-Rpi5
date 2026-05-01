"""
OBD-II service for BMW i3.

Queries standard SAE J1979 OBD2 PIDs over D-CAN (can0, 500 kbps) using
python-can directly (no ELM327/STN hardware). Decodes standard PIDs and
supplements the shared signal state from the decoder service.

BMW i3 standard OBD2 PIDs available on D-CAN (ISO 15765-4):
  Mode 01: live data
  Mode 03: DTCs
  Mode 09: VIN (PID 0x02)
"""

import logging
import struct
import threading
import time
from typing import Optional

import can
import can.interfaces.socketcan

from ..decoder.service import state as shared_state

log = logging.getLogger("obd.service")

CHAN0          = "can0"
OBD_REQ_ID    = 0x7DF          # Broadcast functional address
OBD_RESP_MASK = 0x7F8          # Response IDs 0x7E8–0x7EF
OBD_RESP_BASE = 0x7E8
POLL_INTERVAL = 2.0            # seconds between OBD poll cycles


# ── Standard PID definitions (Mode 01) ────────────────────────────────────────

PIDS = {
    0x04: ("EngineLoad",     lambda b: b[0] / 2.55,     "%"),
    0x05: ("CoolantTemp",    lambda b: b[0] - 40,        "°C"),
    0x0C: ("EngineRPM",      lambda b: ((b[0] << 8) | b[1]) / 4, "rpm"),
    0x0D: ("VehicleSpeed",   lambda b: b[0],             "km/h"),
    0x1F: ("RunTime",        lambda b: (b[0] << 8) | b[1], "s"),
    0x21: ("MIL_Distance",   lambda b: (b[0] << 8) | b[1], "km"),
    0x49: ("RelativeThrottle", lambda b: b[0] / 2.55,   "%"),
    0x5C: ("OilTemp",        lambda b: b[0] - 40,        "°C"),
    0x62: ("ActualEngTorque", lambda b: b[0] - 125,      "%"),
}


def _build_obd_request(mode: int, pid: int) -> bytes:
    return bytes([0x02, mode, pid, 0x00, 0x00, 0x00, 0x00, 0x00])


def _parse_obd_response(data: bytes, mode: int, pid: int) -> Optional[bytes]:
    """Extract payload bytes from a single-frame OBD response."""
    if len(data) < 3:
        return None
    length    = data[0] & 0x0F
    resp_mode = data[1]
    resp_pid  = data[2]
    if resp_mode != mode + 0x40 or resp_pid != pid:
        return None
    return data[3:3 + max(0, length - 2)]


class OBDService:

    def __init__(self):
        self._running = False
        self._bus: Optional[can.BusABC] = None
        self._vin: Optional[str] = None

    def _open_bus(self) -> bool:
        try:
            self._bus = can.interfaces.socketcan.SocketcanBus(
                channel=CHAN0, fd=False
            )
            return True
        except Exception as ex:
            log.error(f"Cannot open {CHAN0} for OBD: {ex}")
            return False

    def _query_pid(self, mode: int, pid: int,
                   timeout: float = 0.5) -> Optional[bytes]:
        """Send a single-frame OBD request and return the response payload."""
        req = can.Message(
            arbitration_id=OBD_REQ_ID,
            data=_build_obd_request(mode, pid),
            is_extended_id=False,
        )
        # Set receive filter for OBD responses
        self._bus.set_filters([{
            "can_id":   OBD_RESP_BASE,
            "can_mask": OBD_RESP_MASK,
            "extended": False,
        }])
        self._bus.send(req)

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            msg = self._bus.recv(timeout=max(0, deadline - time.monotonic()))
            if msg is None:
                break
            payload = _parse_obd_response(bytes(msg.data), mode, pid)
            if payload is not None:
                return payload
        return None

    def _query_vin(self) -> Optional[str]:
        """Query VIN via Mode 09 PID 02 (multi-frame ISO 15765)."""
        # Request VIN
        req = can.Message(
            arbitration_id=OBD_REQ_ID,
            data=bytes([0x02, 0x09, 0x02, 0x00, 0x00, 0x00, 0x00, 0x00]),
            is_extended_id=False,
        )
        self._bus.set_filters([{
            "can_id":   OBD_RESP_BASE,
            "can_mask": OBD_RESP_MASK,
            "extended": False,
        }])
        self._bus.send(req)

        frames = []
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            msg = self._bus.recv(timeout=0.1)
            if msg is None:
                break
            frames.append(bytes(msg.data))

        # Reassemble multi-frame (simplistic — assumes first frame only for short VIN)
        vin_bytes = b""
        for frame in frames:
            frame_type = frame[0] & 0xF0
            if frame_type == 0x00:    # Single frame
                vin_bytes += frame[3:]
            elif frame_type == 0x10:  # First frame
                vin_bytes += frame[4:]
            elif frame_type == 0x20:  # Consecutive
                vin_bytes += frame[1:]

        try:
            vin = vin_bytes[:17].decode("ascii", errors="replace").strip("\x00")
            return vin if len(vin) == 17 else None
        except Exception:
            return None

    def _poll_loop(self) -> None:
        if not self._open_bus():
            return
        log.info("OBD service started, querying PIDs")

        # Query VIN once at startup
        vin = self._query_vin()
        if vin:
            self._vin = vin
            shared_state.update({"OBD.VIN": vin})
            log.info(f"VIN: {vin}")

        while self._running:
            signals = {}
            for pid, (name, decode, unit) in PIDS.items():
                payload = self._query_pid(0x01, pid)
                if payload:
                    try:
                        val = decode(payload)
                        signals[f"OBD.{name}"] = round(float(val), 2)
                    except Exception as ex:
                        log.debug(f"PID 0x{pid:02X} decode error: {ex}")
                time.sleep(0.05)  # brief pause between PIDs

            if signals:
                shared_state.update(signals)
                log.debug(f"OBD update: {signals}")

            time.sleep(POLL_INTERVAL)

        self._bus.shutdown()

    def start(self) -> None:
        self._running = True
        t = threading.Thread(target=self._poll_loop, daemon=True)
        t.start()

    def stop(self) -> None:
        self._running = False
