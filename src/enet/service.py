"""
eNet / DoIP diagnostic service for BMW i3.

Uses:
  - doipclient (ISO 13400)  — TCP/UDP vehicle entity routing
  - udsoncan (ISO 14229)    — UDS service layer

BMW i3 eNet connection:
  - Physical: OBD2 → ENET cable → 100BASE-TX Ethernet port on Pi
  - Protocol: DoIP, vehicle gateway listens on TCP port 6801
  - After routing activation: UDS services available

Supported operations:
  - read_vin()           — ReadDataByIdentifier 0xF190
  - read_odometer()      — ReadDataByIdentifier 0xF410  (BMW-specific)
  - read_coding(did)     — ReadDataByIdentifier arbitrary DID
  - write_coding(did, v) — WriteDataByIdentifier (CAUTION: modifies ECU)
  - ecu_reset(type)      — ECUReset (soft/hard)
  - read_dtcs()          — ReadDTCInformation
  - discover()           — Enumerate vehicle entities via DoIP UDP broadcast

Usage:
    python -m src.enet.service
    # or import ENetService and call methods programmatically
"""

import logging
import os
import struct
import threading
import time
from typing import Any, Dict, List, Optional

log = logging.getLogger("enet.service")

# BMW i3 DoIP gateway defaults
BMW_ENET_HOST  = os.environ.get("I3_ENET_HOST",    "169.254.1.1")
BMW_ENET_PORT  = int(os.environ.get("I3_ENET_PORT", "6801"))
BMW_LOGICAL_ADDR = 0x0010   # ZGW (Central Gateway) logical address
TESTER_ADDR      = 0x0E00   # Tester source address


class ENetService:
    """
    BMW i3 eNet / DoIP / UDS diagnostic interface.

    Call connect() before any UDS operations.
    Always call disconnect() when done.
    """

    def __init__(self, host: str = BMW_ENET_HOST, port: int = BMW_ENET_PORT):
        self.host = host
        self.port = port
        self._doip_client  = None
        self._uds_client   = None
        self._connected    = False

    # ── Connection lifecycle ──────────────────────────────────────────────────

    def connect(self, timeout: float = 5.0) -> bool:
        """Open DoIP channel and activate UDS routing."""
        try:
            import doipclient
            import udsoncan
            import udsoncan.connections
        except ImportError as e:
            raise ImportError(
                "Install doipclient and udsoncan: pip install doipclient udsoncan"
            ) from e

        log.info(f"Connecting to BMW i3 eNet at {self.host}:{self.port}")
        try:
            # --- DoIP transport layer ---
            self._doip_client = doipclient.DoIPClient(
                ecu_ip_address=self.host,
                ecu_logical_address=BMW_LOGICAL_ADDR,
                activation_type=doipclient.DoIPClient.RoutingActivationRequest.Default,
                tcp_port=self.port,
                udp_port=13400,
            )

            # --- UDS client over DoIP ---
            conn = udsoncan.connections.PythonIsoTpConnection(
                # Use DoIP as the transport — wrap doip_client as raw socket
                self._doip_client
            )
            self._uds_client = udsoncan.Client(
                conn,
                request_timeout=timeout,
                config=self._uds_config(),
            )
            self._uds_client.open()
            self._connected = True
            log.info("eNet / DoIP / UDS connection established")
            return True

        except Exception as ex:
            log.error(f"eNet connection failed: {ex}")
            self._connected = False
            return False

    def disconnect(self) -> None:
        if self._uds_client:
            try:
                self._uds_client.close()
            except Exception:
                pass
        if self._doip_client:
            try:
                self._doip_client.close()
            except Exception:
                pass
        self._connected = False
        log.info("eNet disconnected")

    @staticmethod
    def _uds_config() -> dict:
        """Standard UDS client config for BMW."""
        import udsoncan
        return {
            "data_identifiers": {
                0xF190: udsoncan.AsciiCodec(17),   # VIN
                0xF18C: udsoncan.AsciiCodec(20),   # ECU serial
                0xF187: udsoncan.AsciiCodec(11),   # Part number
                0xF410: udsoncan.DidCodec,          # Odometer (BMW raw)
            },
            "exception_on_negative_response": False,
            "exception_on_invalid_response": False,
        }

    # ── DoIP discovery ────────────────────────────────────────────────────────

    def discover(self, timeout: float = 3.0) -> List[dict]:
        """
        Broadcast a DoIP vehicle identification request (UDP 13400)
        and return a list of responding entities.
        """
        import socket
        import struct

        DOIP_VEHICLE_IDENT = b"\x02\xfd\x00\x01\x00\x00\x00\x00"
        entities = []
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.settimeout(timeout)
            try:
                s.sendto(DOIP_VEHICLE_IDENT, ("255.255.255.255", 13400))
                while True:
                    data, addr = s.recvfrom(512)
                    entities.append({"addr": addr[0], "raw": data.hex()})
                    log.info(f"DoIP entity found: {addr[0]}")
            except socket.timeout:
                pass
        return entities

    # ── UDS services ──────────────────────────────────────────────────────────

    def _require_connected(self) -> None:
        if not self._connected:
            raise RuntimeError("Not connected — call connect() first")

    def read_vin(self) -> Optional[str]:
        """Read VIN via UDS ReadDataByIdentifier 0xF190."""
        self._require_connected()
        try:
            resp = self._uds_client.read_data_by_identifier(0xF190)
            if resp.positive:
                return resp.service_data.values[0xF190]
        except Exception as ex:
            log.error(f"read_vin failed: {ex}")
        return None

    def read_odometer(self) -> Optional[int]:
        """
        Read odometer via BMW proprietary DID 0xF410.
        Returns km as integer, or None on failure.
        """
        self._require_connected()
        try:
            resp = self._uds_client.read_data_by_identifier(0xF410)
            if resp.positive:
                raw = resp.service_data.values[0xF410]
                # BMW encodes odometer as 3-byte big-endian in km
                if isinstance(raw, (bytes, bytearray)) and len(raw) >= 3:
                    return struct.unpack(">I", b"\x00" + raw[:3])[0]
        except Exception as ex:
            log.error(f"read_odometer failed: {ex}")
        return None

    def read_data(self, did: int) -> Optional[bytes]:
        """Generic ReadDataByIdentifier for any DID."""
        self._require_connected()
        try:
            resp = self._uds_client.read_data_by_identifier(did)
            if resp.positive:
                return resp.service_data.values.get(did)
            log.warning(f"Negative response for DID 0x{did:04X}: "
                        f"NRC=0x{resp.code:02X}")
        except Exception as ex:
            log.error(f"read_data(0x{did:04X}) failed: {ex}")
        return None

    def write_data(self, did: int, value: bytes) -> bool:
        """
        WriteDataByIdentifier — USE WITH EXTREME CAUTION.
        Incorrect writes can disable ECU functions.
        """
        self._require_connected()
        log.warning(f"Writing DID 0x{did:04X}: {value.hex()}")
        try:
            resp = self._uds_client.write_data_by_identifier(did, value)
            return resp.positive
        except Exception as ex:
            log.error(f"write_data(0x{did:04X}) failed: {ex}")
        return False

    def ecu_reset(self, reset_type: int = 0x01) -> bool:
        """
        ECUReset:
          0x01 = hard reset
          0x02 = key off / on reset
          0x03 = soft reset
        """
        self._require_connected()
        log.warning(f"ECUReset type=0x{reset_type:02X}")
        try:
            resp = self._uds_client.ecu_reset(reset_type)
            return resp.positive
        except Exception as ex:
            log.error(f"ecu_reset failed: {ex}")
        return False

    def read_dtcs(self) -> List[dict]:
        """Read all stored DTCs (ReadDTCInformation, subfunction 0x02)."""
        self._require_connected()
        dtcs = []
        try:
            import udsoncan
            resp = self._uds_client.get_dtc_by_status_mask(0xFF)
            if resp.positive:
                for dtc in resp.service_data.dtcs:
                    dtcs.append({
                        "code":   f"P{dtc.id:04X}",
                        "status": dtc.status.raw_value,
                    })
        except Exception as ex:
            log.error(f"read_dtcs failed: {ex}")
        return dtcs

    def clear_dtcs(self) -> bool:
        """Clear all stored DTCs (ClearDiagnosticInformation 0xFFFFFF)."""
        self._require_connected()
        log.warning("Clearing all DTCs")
        try:
            resp = self._uds_client.clear_dtc(group=0xFFFFFF)
            return resp.positive
        except Exception as ex:
            log.error(f"clear_dtcs failed: {ex}")
        return False

    # ── Session control ───────────────────────────────────────────────────────

    def enter_extended_session(self) -> bool:
        """Enter extended diagnostic session (required before writing)."""
        self._require_connected()
        try:
            import udsoncan
            resp = self._uds_client.change_session(
                udsoncan.services.DiagnosticSessionControl.Session.extendedDiagnosticSession
            )
            return resp.positive
        except Exception as ex:
            log.error(f"enter_extended_session failed: {ex}")
        return False

    def enter_default_session(self) -> bool:
        """Return to default session."""
        self._require_connected()
        try:
            import udsoncan
            resp = self._uds_client.change_session(
                udsoncan.services.DiagnosticSessionControl.Session.defaultSession
            )
            return resp.positive
        except Exception as ex:
            log.error(f"enter_default_session failed: {ex}")
        return False


def run() -> None:
    """Interactive CLI-like test loop for the eNet service."""
    import signal as _signal

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    svc = ENetService()
    running = [True]

    def _stop(sig, _f):
        running[0] = False
        svc.disconnect()

    _signal.signal(_signal.SIGTERM, _stop)
    _signal.signal(_signal.SIGINT,  _stop)

    log.info("Starting eNet discovery...")
    entities = svc.discover()
    log.info(f"Found {len(entities)} DoIP entity(ies): {entities}")

    if svc.connect():
        vin = svc.read_vin()
        log.info(f"VIN: {vin}")
        odo = svc.read_odometer()
        log.info(f"Odometer: {odo} km")
        dtcs = svc.read_dtcs()
        log.info(f"DTCs: {dtcs}")
        svc.disconnect()


if __name__ == "__main__":
    run()
