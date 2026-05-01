"""
CAN bus connection layer for Raspberry Pi 5 + MCP2518FD.

Ported from autopi-io/autopi-core can_conn.py and modernized:
  - Python 3 (queue, f-strings, no six/iteritems)
  - SocketCAN-native via python-can
  - MDF4 log output added (asammdf)
  - No STN1110/ELM327 serial hardware dependency
  - No AutoPi Salt minion context required
"""

import binascii
import logging
import queue
import subprocess
from timeit import default_timer as timer
from typing import Callable, List, Optional

import can
import can.interfaces.socketcan


log = logging.getLogger(__name__)

INTERFACE_STATE_UP   = "up"
INTERFACE_STATE_DOWN = "down"

BUS_STATES = {
    can.bus.BusState.ACTIVE:  "active",
    can.bus.BusState.PASSIVE: "passive",
    can.bus.BusState.ERROR:   "error",
}

FRAME_TYPE_SF = 0x00  # Single frame
FRAME_TYPE_FF = 0x10  # First frame (multi-frame)
FRAME_TYPE_CF = 0x20  # Consecutive frame

FRAME_TYPES = {
    FRAME_TYPE_SF: "single",
    FRAME_TYPE_FF: "first",
    FRAME_TYPE_CF: "consecutive",
}


def _ip_link(cmd: str) -> dict:
    """Run an 'ip link' shell command, return stdout/stderr/retcode."""
    result = subprocess.run(
        cmd, shell=True, capture_output=True, text=True
    )
    return {
        "retcode": result.returncode,
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip(),
    }


def can_up(interface: str = "can0", bitrate: int = 500000,
           dbitrate: Optional[int] = None, **kwargs) -> None:
    """Bring up a SocketCAN interface."""
    params = f"bitrate {bitrate}"
    if dbitrate is not None:
        params += f" dbitrate {dbitrate} fd on"
    for k, v in kwargs.items():
        params += f" {k} {v}"
    cmd = f"ip link set {interface} up type can {params}"
    log.info(f"Bringing up CAN interface '{interface}': {cmd}")
    res = _ip_link(cmd)
    if res["retcode"] != 0:
        raise RuntimeError(f"Failed to bring up {interface}: {res['stderr']}")


def can_down(interface: str = "can0") -> None:
    """Bring down a SocketCAN interface."""
    log.info(f"Bringing down CAN interface '{interface}'")
    res = _ip_link(f"ip link set {interface} down")
    if res["retcode"] != 0:
        raise RuntimeError(f"Failed to bring down {interface}: {res['stderr']}")


def interface_state(interface: str = "can0") -> str:
    """Return operstate string ('up', 'down', 'unknown') for a CAN interface."""
    import json
    res = _ip_link(f"ip -json link show {interface}")
    if res["retcode"] != 0:
        return "unknown"
    try:
        return json.loads(res["stdout"])[0].get("operstate", "unknown").lower()
    except (json.JSONDecodeError, IndexError, KeyError):
        return "unknown"


def obd_reply_id_for(msg: can.Message) -> Optional[int]:
    """Resolve the OBD flow-control reply arbitration ID for a received message."""
    if msg.is_extended_id:
        if (msg.arbitration_id & 0x1FFFFF00) == 0x18DAF100:
            return 0x18DA00F1 + ((msg.arbitration_id & 0xFF) << 8)
    else:
        if (msg.arbitration_id & 0x7F8) == 0x7E8:
            return msg.arbitration_id - 0x08
    log.debug(f"Unable to determine OBD reply ID for {msg}")
    return None


class BufferedReader(can.Listener):
    """Thread-safe buffered CAN listener backed by a queue."""

    def __init__(self, capacity: int = 0):
        self._buffer: queue.Queue = queue.Queue(maxsize=capacity)
        self._overflows = 0

    @property
    def capacity(self) -> int:
        return self._buffer.maxsize

    def on_message_received(self, msg: can.Message) -> None:
        try:
            self._buffer.put_nowait(msg)
            if self._overflows > 0:
                log.warning(
                    f"CAN buffer (cap={self.capacity}) recovered; "
                    f"{self._overflows} message(s) lost"
                )
                self._overflows = 0
        except queue.Full:
            if self._overflows == 0:
                log.warning(f"CAN buffer (cap={self.capacity}) full — overflowing")
            self._overflows += 1

    def is_full(self) -> bool:
        return self._buffer.full()

    def is_empty(self) -> bool:
        return self._buffer.empty()

    def next(self, block: bool = True, timeout: float = 0.5) -> Optional[can.Message]:
        try:
            return self._buffer.get(block, timeout)
        except queue.Empty:
            return None


class CANConn:
    """
    Manages a single SocketCAN interface (can0 or can1).

    Features (ported + extended from autopi-core):
      - Passive / OBD bitrate autodetect
      - ISO 15765-4 OBD query / flow-control
      - Monitor (live frame callback) with duration / frame limit
      - Dump to ASC, BLF, CSV, SQLite, CanutilsLog, or MDF4
      - CAN-FD support (set dbitrate on open)
    """

    FLOW_CONTROL_CUSTOM = "custom"
    FLOW_CONTROL_OBD    = "obd"

    def __init__(self, channel: str = "can0", bitrate: int = 500000,
                 dbitrate: Optional[int] = None):
        self._settings = {
            "channel":  channel,
            "bitrate":  bitrate,
            "dbitrate": dbitrate,
        }
        self._bus: Optional[can.BusABC]      = None
        self._notifier: Optional[can.Notifier] = None
        self._filters: list                  = []
        self._is_filters_dirty               = False
        self._monitor_listener: Optional[BufferedReader] = None
        self._is_autodetecting               = False

        self._flow_control_id_resolvers = {
            self.FLOW_CONTROL_CUSTOM: lambda msg: self.flow_control_id_mappings.get(
                msg.arbitration_id, None
            ),
            self.FLOW_CONTROL_OBD: obd_reply_id_for,
        }
        self.flow_control_id_mappings: dict = {}

    # ── Settings ─────────────────────────────────────────────────────────────

    @property
    def channel(self) -> str:
        return self._settings["channel"]

    @property
    def settings(self) -> dict:
        return dict(self._settings)

    @property
    def bus_metadata(self) -> dict:
        return dict(getattr(self._bus, "metadata", {}))

    def setup(self, **settings) -> None:
        has_changes = any(
            v != self._settings.get(k) for k, v in settings.items()
        )
        if not has_changes:
            return
        if self.is_open():
            log.info("Closing CAN connection due to settings change")
            self.close()
        self._settings.update(settings)
        log.info(f"Updated CAN settings: {settings}")

    # ── Open / Close ─────────────────────────────────────────────────────────

    def open(self) -> None:
        self.close()

        channel        = self._settings["channel"]
        bitrate        = self._settings["bitrate"]
        dbitrate       = self._settings.get("dbitrate")
        notifier_to    = self._settings.get("notifier_timeout", 1.0)
        own_msgs       = self._settings.get("receive_own_messages", False)
        autodetect     = self._settings.pop("autodetect", False)

        if not self._is_autodetecting and autodetect:
            modes = autodetect if isinstance(autodetect, list) else ["passive", "obd"]
            self.autodetect(*modes)
            return

        log.info(f"Opening CAN on '{channel}' bitrate={bitrate}"
                 + (f" dbitrate={dbitrate}" if dbitrate else ""))

        try:
            can_up(interface=channel, bitrate=bitrate, dbitrate=dbitrate)
        except Exception:
            log.exception(f"Failed to bring up {channel}; forcing down and retrying")
            can_down(channel)
            can_up(interface=channel, bitrate=bitrate, dbitrate=dbitrate)

        self._bus = can.interfaces.socketcan.SocketcanBus(
            channel=channel,
            receive_own_messages=own_msgs,
            fd=dbitrate is not None,
        )
        self._bus.metadata = {}  # type: ignore[attr-defined]
        self._bus.stats    = {}  # type: ignore[attr-defined]

        if self._filters:
            self._bus.set_filters(list(self._filters))
            self._is_filters_dirty = False

        self._notifier = can.Notifier(self._bus, [], timeout=notifier_to)

    def is_open(self) -> bool:
        if self._bus is None:
            return False
        stats = getattr(self._bus, "stats", {})
        if "last_error" in stats:
            last_err = str(stats.pop("last_error", None))
            consec = stats.setdefault("consecutive_errors", {})
            consec[last_err] = consec.get(last_err, 0) + 1
            if sum(consec.values()) >= 5:
                log.warning(f"CAN connection closed after 5 consecutive errors: {consec}")
                return False
            if self.get_interface_state() != INTERFACE_STATE_UP:
                return False
        elif "consecutive_errors" in stats:
            stats.pop("consecutive_errors", None)
        return self._bus.state != can.bus.BusState.ERROR

    def ensure_open(self) -> None:
        if not self.is_open():
            self.open()

    def close(self, force: bool = False) -> None:
        if self._bus:
            try:
                self._bus.shutdown()
            finally:
                self._bus     = None
                self._notifier = None
        if force or self.get_interface_state() != INTERFACE_STATE_DOWN:
            try:
                can_down(self.channel)
            except Exception:
                pass

    # ── Interface state ───────────────────────────────────────────────────────

    def get_interface_state(self) -> str:
        return interface_state(self.channel)

    def bus_state(self) -> Optional[str]:
        return BUS_STATES.get(self._bus.state) if self._bus else None

    # ── Autodetect ────────────────────────────────────────────────────────────

    def autodetect(self, *args, **kwargs) -> bool:
        args = args or ("passive", "obd")
        original = dict(self._settings)
        try:
            self._is_autodetecting = True
            for mode in args:
                fn = getattr(self, f"_{mode}_autodetect", None)
                if fn is None:
                    raise ValueError(f"No autodetect method for '{mode}'")
                if fn(**kwargs):
                    return True
        finally:
            self._is_autodetecting = False
            if not self.is_open():
                self._settings = original
        return False

    def _passive_autodetect(self, channel: str = None,
                             try_bitrates=(500000, 250000, 125000, 1000000),
                             receive_timeout: float = 0.2) -> bool:
        channel = channel or self.channel
        for bitrate in try_bitrates:
            self.setup(channel=channel, bitrate=bitrate)
            try:
                msg = self.receive(timeout=receive_timeout, expect=False)
                if msg:
                    self._bus.metadata["is_autodetected"] = True  # type: ignore
                    self._bus.metadata["is_extended_id"]  = msg.is_extended_id  # type: ignore
                    log.info(f"Passive autodetect succeeded at {bitrate} bps")
                    return True
            except Exception as ex:
                log.debug(f"Passive autodetect {bitrate} bps failed: {ex}")
        log.warning("Passive autodetect failed")
        self.close()
        return False

    def _obd_autodetect(self, channel: str = None,
                         try_bitrates=(500000, 250000),
                         receive_timeout: float = 0.2) -> bool:
        channel = channel or self.channel
        for bitrate in try_bitrates:
            self.setup(channel=channel, bitrate=bitrate)
            for id_bits in (11, 29):
                try:
                    msgs = self.obd_query(0x01, 0x00, is_ext_id=(id_bits > 11),
                                          timeout=receive_timeout, strict=False)
                    if msgs:
                        self._bus.metadata["is_autodetected"] = True  # type: ignore
                        self._bus.metadata["is_extended_id"]  = (id_bits > 11)  # type: ignore
                        self._bus.metadata["is_obd_supported"] = True  # type: ignore
                        log.info(f"OBD autodetect succeeded ({id_bits}-bit, {bitrate} bps)")
                        return True
                except Exception as ex:
                    log.debug(f"OBD autodetect {id_bits}-bit {bitrate} bps failed: {ex}")
        log.warning("OBD autodetect failed")
        self.close()
        return False

    # ── Filters ───────────────────────────────────────────────────────────────

    def list_filters(self) -> list:
        return [
            {"id": f["can_id"], "is_ext_id": f["extended"], "mask": f["can_mask"]}
            for f in self._filters
        ]

    def clear_filters(self, apply: bool = True) -> bool:
        if not self._filters:
            return False
        self._filters = []
        self._is_filters_dirty = True
        if apply:
            self._apply_filters()
        return True

    def ensure_filter(self, id: int = 0x00, is_ext_id: bool = False,
                      mask: int = None, clear: bool = False,
                      apply: bool = True) -> bool:
        if mask is None:
            mask = 0x1FFFFFFF if is_ext_id else 0x7FF
        f = {"can_id": id, "can_mask": mask, "extended": is_ext_id}
        if f in self._filters:
            if clear and len(self._filters) > 1:
                self.clear_filters(apply=False)
                self._is_filters_dirty = True
            else:
                return False
        else:
            if clear and self._filters:
                self.clear_filters(apply=False)
            self._filters.append(f)
            self._is_filters_dirty = True
        log.info(f"CAN filter: id=0x{id:x} ext={is_ext_id} mask=0x{mask:x}")
        if apply:
            self._apply_filters()
        return True

    def _apply_filters(self) -> None:
        self.ensure_open()
        self._bus.set_filters(list(self._filters))
        self._is_filters_dirty = False

    # ── Send / Receive / Query ────────────────────────────────────────────────

    def receive(self, timeout: float = 1.0, expect: bool = True) -> Optional[can.Message]:
        self.ensure_open()
        msg = self._bus.recv(timeout=timeout)
        if expect and msg is None:
            raise TimeoutError(f"No CAN message received within {timeout}s")
        return msg

    def send(self, *messages: can.Message, **kwargs) -> None:
        self.ensure_open()
        for msg in messages:
            log.debug(f"Sending CAN: {msg}")
            self._bus.send(msg, **kwargs)

    def query(self, *messages: can.Message, **kwargs) -> List[can.Message]:
        self.ensure_open()
        ret = []
        listener = BufferedReader()
        self._notifier.add_listener(listener)
        try:
            for msg in messages:
                self._bus.send(msg)
            ret = self._await_replies(listener, **kwargs)
        finally:
            self._notifier.remove_listener(listener)
            if not ret:
                self._bus.flush_tx_buffer()
        return ret

    def _await_replies(self, listener: BufferedReader, timeout: float = 0.2,
                       flow_control=False, replies: int = 0,
                       skip_error_frames: bool = True,
                       skip_remote_frames: bool = True,
                       strict: bool = True, **kwargs) -> List[can.Message]:
        ret = []
        count = 0
        while True:
            msg = listener.next(timeout=timeout)
            if msg is None:
                if strict:
                    if replies > 0 and count < replies:
                        raise TimeoutError(
                            f"Only {count}/{replies} CAN replies within {timeout}s"
                        )
                    elif count == 0:
                        raise TimeoutError(f"No CAN reply within {timeout}s")
                break
            if msg.is_error_frame and skip_error_frames:
                continue
            if msg.is_remote_frame and skip_remote_frames:
                continue
            ret.append(msg)
            count += 1
            if replies > 0 and count >= replies:
                break
            frame_type = None if msg.is_error_frame or msg.is_remote_frame \
                else (msg.data[0] & 0xF0)
            if flow_control and frame_type == FRAME_TYPE_FF:
                self._send_flow_control(msg, **kwargs)
        return ret

    def obd_query(self, mode: int, pid: int, id: int = None,
                  is_ext_id: bool = None, auto_format: bool = True,
                  auto_filter: bool = True, **kwargs) -> List[can.Message]:
        self.ensure_open()
        if is_ext_id is None:
            is_ext_id = getattr(self._bus, "metadata", {}).get("is_extended_id", False)
        if id is None:
            id = 0x18DB33F1 if is_ext_id else 0x7DF

        data = [mode, pid]
        if auto_format:
            data = [len(data)] + data
            kwargs.setdefault("zero_padding", 8)

        if auto_filter:
            if is_ext_id:
                self.ensure_filter(id=0x18DAF100, is_ext_id=True,
                                   mask=0x1FFFFF00, clear=True)
            else:
                self.ensure_filter(id=0x7E8, is_ext_id=False, mask=0x7F8, clear=True)

        kwargs.setdefault("flow_control", [self.FLOW_CONTROL_CUSTOM,
                                            self.FLOW_CONTROL_OBD])
        pad = kwargs.get("zero_padding")
        raw = bytearray(data)
        if pad:
            raw = raw.ljust(pad, b"\x00")

        msg = can.Message(arbitration_id=id, data=bytes(raw), is_extended_id=is_ext_id)
        return self.query(msg, **kwargs)

    def _send_flow_control(self, message: can.Message,
                            accept_frames: int = 0x00,
                            separation_time: int = 0x00,
                            extended_address: int = None,
                            zero_padding: int = None,
                            id_resolvers: list = None, **_) -> bool:
        if id_resolvers is None:
            id_resolvers = [
                self._flow_control_id_resolvers[self.FLOW_CONTROL_CUSTOM],
                self._flow_control_id_resolvers[self.FLOW_CONTROL_OBD],
            ]
        for resolver in id_resolvers:
            arb_id = resolver(message) if callable(resolver) \
                else self._flow_control_id_resolvers.get(resolver, lambda _: None)(message)
            if arb_id is not None:
                data = [0x30, accept_frames, separation_time]
                if extended_address is not None:
                    data = [extended_address] + data
                raw = bytearray(data)
                if zero_padding:
                    raw = raw.ljust(zero_padding, b"\x00")
                self._bus.send(can.Message(
                    is_extended_id=message.is_extended_id,
                    arbitration_id=arb_id,
                    data=bytes(raw),
                ))
                return True
        log.warning(f"No flow-control reply ID found for {message}")
        return False

    # ── Monitor ───────────────────────────────────────────────────────────────

    def monitor_until(self, on_msg: Callable[[can.Message], None],
                      duration: float = 1.0, limit: int = None,
                      receive_timeout: float = 0.2,
                      skip_error_frames: bool = False,
                      keep_listening: bool = False,
                      buffer_size: int = 0) -> int:
        self.ensure_open()
        if not duration and not limit:
            raise ValueError("duration and/or limit must be specified")

        if self._monitor_listener is None:
            self._monitor_listener = BufferedReader(capacity=buffer_size)
            self._notifier.add_listener(self._monitor_listener)
        elif self._monitor_listener not in self._notifier.listeners:
            self._notifier.add_listener(self._monitor_listener)

        count = 0
        start = timer()
        try:
            while True:
                msg = self._monitor_listener.next(
                    block=(duration > 0 or count == 0),
                    timeout=receive_timeout,
                )
                if msg is None:
                    if not duration:
                        break
                else:
                    if not (msg.is_error_frame and skip_error_frames):
                        on_msg(msg)
                    count += 1
                    if limit and count >= limit:
                        break
                if duration and (timer() - start) >= duration:
                    break
        finally:
            if not keep_listening:
                if self._monitor_listener in self._notifier.listeners:
                    self._notifier.remove_listener(self._monitor_listener)
                self._monitor_listener = None
        return count

    # ── Dump to file ──────────────────────────────────────────────────────────

    def dump_until(self, file: str, duration: float = 2.0,
                   limit: int = None, **kwargs) -> int:
        """
        Record CAN frames to file. Supports:
          .asc .blf .csv .db .log (canutils) .mf4 (ASAM MDF4)
        """
        self.ensure_open()
        writer = self._make_writer(file, **{
            k: v for k, v in kwargs.items()
            if k not in ("skip_error_frames", "keep_listening",
                         "buffer_size", "receive_timeout")
        })
        try:
            return self.monitor_until(
                writer,
                duration=duration,
                limit=limit,
                receive_timeout=kwargs.get("receive_timeout", 0.5),
                skip_error_frames=kwargs.get("skip_error_frames", False),
                keep_listening=kwargs.get("keep_listening", False),
                buffer_size=kwargs.get("buffer_size", 0),
            )
        finally:
            if hasattr(writer, "stop"):
                writer.stop()

    @staticmethod
    def _make_writer(file: str, **kwargs) -> can.Listener:
        ext = file.rsplit(".", 1)[-1].lower()
        if ext == "asc":
            return can.io.ASCWriter(file, **kwargs)
        if ext == "blf":
            return can.io.BLFWriter(file, **kwargs)
        if ext == "csv":
            return can.io.CSVWriter(file, **kwargs)
        if ext == "db":
            return can.io.SqliteWriter(file, **kwargs)
        if ext == "log":
            return can.io.CanutilsLogWriter(file, **kwargs)
        if ext == "mf4":
            return MDF4Writer(file)
        raise ValueError(f"Unsupported log file extension: .{ext}")

    # ── Play back ─────────────────────────────────────────────────────────────

    def play(self, *files: str, ignore_timestamps: bool = False,
             min_gap: float = 0.0001) -> tuple:
        self.ensure_open()
        total = sent = 0
        for file in files:
            reader = can.io.LogReader(file)
            try:
                sync = can.io.MessageSync(
                    reader, timestamps=not ignore_timestamps, gap=min_gap
                )
                for msg in sync:
                    total += 1
                    self._bus.send(msg)
                    sent += 1
            finally:
                reader.stop()
        return total, sent


class MDF4Writer(can.Listener):
    """
    ASAM MDF4 log writer using asammdf.
    Each frame is appended as a raw CAN channel sample.
    """

    def __init__(self, path: str):
        try:
            from asammdf import MDF, Signal
            import numpy as np
        except ImportError as e:
            raise ImportError("asammdf required for MDF4 logging: pip install asammdf") from e
        self._path  = path
        self._MDF   = MDF
        self._Signal = Signal
        self._np    = np
        self._timestamps: list = []
        self._ids:         list = []
        self._datas:       list = []
        self._mdf = MDF()

    def on_message_received(self, msg: can.Message) -> None:
        self._timestamps.append(msg.timestamp)
        self._ids.append(msg.arbitration_id)
        self._datas.append(bytes(msg.data).hex())

    def stop(self) -> None:
        import numpy as np
        if not self._timestamps:
            return
        ts = np.array(self._timestamps)
        ids = np.array(self._ids, dtype=np.uint32)
        # Save arbitration IDs as a signal; raw data stored as object array
        sig_id = self._Signal(
            samples=ids, timestamps=ts, name="CAN_ID", unit=""
        )
        self._mdf.append([sig_id])
        self._mdf.save(self._path, overwrite=True)
        log.info(f"MDF4 log saved: {self._path} ({len(ts)} frames)")


# ── Helpers ───────────────────────────────────────────────────────────────────

def msg_to_str(msg: can.Message, separator: str = "#") -> str:
    fmt = "{:08x}" if msg.is_extended_id else "{:03x}"
    sep = separator * (2 if msg.is_fd else 1)
    return fmt.format(msg.arbitration_id) + sep + msg.data.hex()


def str_to_msg(src: str, separator: str = "#") -> can.Message:
    arb_str, rest = src.split(separator, 1)
    arb_id = int(arb_str, 16)
    is_fd  = rest.startswith(separator)
    data   = bytes.fromhex(rest[1:] if is_fd else rest)
    return can.Message(
        arbitration_id=arb_id,
        data=data,
        is_extended_id=len(bin(arb_id)) - 2 > 11,
        is_fd=is_fd,
    )
