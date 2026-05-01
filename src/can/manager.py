"""
CAN bus manager service — runs as a long-lived process, exposes a
JSON-over-Unix-socket API so other services (decoder, dashboard) can
send queries, monitor frames, and send messages.

Usage:
    python -m src.can.manager
    systemctl start i3autopi-can
"""

import json
import logging
import os
import signal
import socket
import threading
from typing import Optional

from .conn import CANConn, msg_to_str, str_to_msg


SOCKET_PATH  = "/run/i3autopi/can.sock"
DEFAULT_CHAN0 = os.environ.get("I3_CAN0_CHANNEL", "can0")
DEFAULT_CHAN1 = os.environ.get("I3_CAN1_CHANNEL", "can1")
LOG_DIR       = os.environ.get("I3_LOG_DIR", "/var/log/i3autopi")

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
log = logging.getLogger("can.manager")


class CANManager:

    def __init__(self):
        self.conns = {
            "can0": CANConn(channel=DEFAULT_CHAN0, bitrate=500000),
            "can1": CANConn(channel=DEFAULT_CHAN1, bitrate=100000),
        }
        self._running = False
        self._lock = threading.Lock()

    # ── Public command dispatch ───────────────────────────────────────────────

    def dispatch(self, req: dict) -> dict:
        cmd  = req.get("cmd", "")
        chan = req.get("channel", "can0")
        conn = self.conns.get(chan)
        if conn is None:
            return {"error": f"Unknown channel: {chan}"}
        try:
            if cmd == "status":
                return self._status(conn, chan)
            elif cmd == "obd_query":
                return self._obd_query(conn, req)
            elif cmd == "monitor":
                return self._monitor(conn, req)
            elif cmd == "send":
                return self._send(conn, req)
            elif cmd == "dump":
                return self._dump(conn, req)
            elif cmd == "autodetect":
                modes = req.get("modes", ["passive", "obd"])
                ok = conn.autodetect(*modes)
                return {"ok": ok, "settings": conn.settings}
            else:
                return {"error": f"Unknown command: {cmd}"}
        except Exception as ex:
            log.exception(f"Error dispatching {cmd}")
            return {"error": str(ex)}

    def _status(self, conn: CANConn, chan: str) -> dict:
        return {
            "channel":     chan,
            "is_open":     conn.is_open(),
            "bus_state":   conn.bus_state(),
            "iface_state": conn.get_interface_state(),
            "settings":    conn.settings,
            "metadata":    conn.bus_metadata,
        }

    def _obd_query(self, conn: CANConn, req: dict) -> dict:
        msgs = conn.obd_query(
            mode      = req["mode"],
            pid       = req["pid"],
            is_ext_id = req.get("is_ext_id"),
            timeout   = req.get("timeout", 0.5),
            strict    = req.get("strict", False),
        )
        return {"values": [msg_to_str(m) for m in msgs]}

    def _monitor(self, conn: CANConn, req: dict) -> dict:
        results = []
        conn.monitor_until(
            on_msg=lambda m: results.append(msg_to_str(m)),
            duration=req.get("duration", 1.0),
            limit=req.get("limit"),
            skip_error_frames=req.get("skip_error_frames", True),
        )
        return {"values": results}

    def _send(self, conn: CANConn, req: dict) -> dict:
        import can as _can
        msgs = [str_to_msg(m) if isinstance(m, str) else _can.Message(**m)
                for m in req.get("messages", [])]
        conn.send(*msgs)
        return {"sent": len(msgs)}

    def _dump(self, conn: CANConn, req: dict) -> dict:
        path     = req.get("path", f"{LOG_DIR}/can_dump.mf4")
        duration = req.get("duration", 10.0)
        count    = conn.dump_until(path, duration=duration)
        return {"path": path, "frames": count}

    # ── Unix socket server ───────────────────────────────────────────────────

    def serve(self) -> None:
        os.makedirs(os.path.dirname(SOCKET_PATH), exist_ok=True)
        if os.path.exists(SOCKET_PATH):
            os.unlink(SOCKET_PATH)

        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(SOCKET_PATH)
        srv.listen(5)
        self._running = True
        log.info(f"CAN manager listening on {SOCKET_PATH}")

        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT,  self._handle_signal)

        try:
            while self._running:
                srv.settimeout(1.0)
                try:
                    conn_fd, _ = srv.accept()
                    threading.Thread(
                        target=self._handle_client,
                        args=(conn_fd,),
                        daemon=True,
                    ).start()
                except socket.timeout:
                    continue
        finally:
            srv.close()
            for c in self.conns.values():
                c.close()
            log.info("CAN manager stopped")

    def _handle_client(self, conn_fd: socket.socket) -> None:
        try:
            data = b""
            while chunk := conn_fd.recv(4096):
                data += chunk
                if data.endswith(b"\n"):
                    break
            req  = json.loads(data.decode())
            resp = self.dispatch(req)
            conn_fd.sendall((json.dumps(resp) + "\n").encode())
        except Exception:
            log.exception("Error handling client")
        finally:
            conn_fd.close()

    def _handle_signal(self, sig, frame) -> None:
        log.info(f"Received signal {sig}, shutting down")
        self._running = False


def send_command(req: dict, socket_path: str = SOCKET_PATH) -> dict:
    """Helper: send a JSON command to the CAN manager and return the response."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.connect(socket_path)
        s.sendall((json.dumps(req) + "\n").encode())
        data = b""
        while chunk := s.recv(4096):
            data += chunk
            if data.endswith(b"\n"):
                break
        return json.loads(data.decode())


if __name__ == "__main__":
    CANManager().serve()
