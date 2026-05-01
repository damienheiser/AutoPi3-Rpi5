"""
BMW i3 CAN signal decoder service.

Listens on can0 (PT-CAN/D-CAN 500 kbps) and can1 (K-CAN 100 kbps),
decodes frames against the BMW i3 DBC file using cantools, and publishes
decoded signals to an in-process shared state dict (readable by the
dashboard via shared memory or a unix socket).

Run standalone:
    python -m src.decoder.service
"""

import json
import logging
import os
import signal
import threading
import time
from pathlib import Path
from typing import Dict, Optional

import can
import cantools

log = logging.getLogger("decoder.service")

DBC_PATH    = Path(__file__).parent.parent.parent / "dbc" / "bmw_i3.dbc"
CHAN0       = os.environ.get("I3_CAN0_CHANNEL", "can0")
CHAN1       = os.environ.get("I3_CAN1_CHANNEL", "can1")
STATE_FILE  = "/run/i3autopi/signals.json"
PUBLISH_HZ  = 2   # Write state file at most this many times per second


class SignalState:
    """Thread-safe shared signal dictionary."""

    def __init__(self):
        self._data: Dict[str, dict] = {}
        self._lock = threading.Lock()
        self._updated = threading.Event()

    def update(self, signals: dict) -> None:
        with self._lock:
            self._data.update(signals)
        self._updated.set()

    def snapshot(self) -> dict:
        with self._lock:
            return dict(self._data)

    def wait(self, timeout: float = 1.0) -> bool:
        changed = self._updated.wait(timeout=timeout)
        self._updated.clear()
        return changed


# Global signal state — imported by dashboard
state = SignalState()


class BMWi3Decoder:

    def __init__(self):
        log.info(f"Loading DBC: {DBC_PATH}")
        self._db = cantools.database.load_file(str(DBC_PATH))
        self._running = False
        self._threads: list = []

    def _decode_frame(self, msg: can.Message) -> Optional[dict]:
        try:
            frame = self._db.get_message_by_frame_id(msg.arbitration_id)
            decoded = frame.decode(msg.data, decode_choices=False)
            return {f"{frame.name}.{k}": float(v) for k, v in decoded.items()}
        except KeyError:
            return None  # Unknown frame — not in DBC
        except Exception as ex:
            log.debug(f"Decode error for ID 0x{msg.arbitration_id:X}: {ex}")
            return None

    def _listen(self, channel: str, bitrate: int) -> None:
        """Bring up a SocketCAN interface and listen continuously."""
        import subprocess
        log.info(f"Starting listener on {channel} @ {bitrate} bps")
        subprocess.run(
            f"ip link set {channel} up type can bitrate {bitrate}",
            shell=True, check=False
        )
        try:
            bus = can.Bus(channel=channel, bustype="socketcan")
        except Exception as ex:
            log.error(f"Cannot open {channel}: {ex}")
            return

        log.info(f"Listening on {channel}")
        try:
            while self._running:
                msg = bus.recv(timeout=1.0)
                if msg is None:
                    continue
                decoded = self._decode_frame(msg)
                if decoded:
                    state.update(decoded)
        finally:
            bus.shutdown()

    def _publisher(self) -> None:
        """Periodically write decoded state to STATE_FILE for the dashboard."""
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        interval = 1.0 / PUBLISH_HZ
        while self._running:
            time.sleep(interval)
            snap = state.snapshot()
            snap["_ts"] = time.time()
            try:
                tmp = STATE_FILE + ".tmp"
                with open(tmp, "w") as f:
                    json.dump(snap, f)
                os.replace(tmp, STATE_FILE)
            except Exception as ex:
                log.warning(f"Failed to write state file: {ex}")

    def start(self) -> None:
        self._running = True
        pairs = [(CHAN0, 500000), (CHAN1, 100000)]
        for chan, rate in pairs:
            t = threading.Thread(
                target=self._listen, args=(chan, rate), daemon=True
            )
            t.start()
            self._threads.append(t)

        pub = threading.Thread(target=self._publisher, daemon=True)
        pub.start()
        self._threads.append(pub)

    def stop(self) -> None:
        self._running = False
        for t in self._threads:
            t.join(timeout=3)


def run() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    decoder = BMWi3Decoder()
    decoder.start()

    def _sig(sig, _frame):
        log.info("Stopping decoder service")
        decoder.stop()

    signal.signal(signal.SIGTERM, _sig)
    signal.signal(signal.SIGINT,  _sig)

    # Keep main thread alive
    while decoder._running:
        time.sleep(1)


if __name__ == "__main__":
    run()
