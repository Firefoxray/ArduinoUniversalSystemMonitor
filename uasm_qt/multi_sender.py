"""One sampler, independent bounded transport workers, explicit target identity."""
from __future__ import annotations
import ipaddress
import os
import json
import platform
import socket
import sys
import threading
import time
from dataclasses import dataclass
import serial
from serial.tools import list_ports
from .backend import service_state
from .protocol import clean_field
from .wifi import verified_board, assignment, pair_socket, PairingRejected

@dataclass(frozen=True)
class Target:
    kind: str
    port: str
    serial: str = ""
    pid: int = 0
    name: str = ""
    discovery: int = 5001

    @property
    def label(self):
        return f"{self.kind.upper()} {self.name or self.port} ({self.port})" if self.name else f"{self.kind.upper()} {self.port}"

def parse_targets(raw):
    try:
        items = json.loads(raw)
        if not isinstance(items, list) or not 1 <= len(items) <= 16:
            raise ValueError("Select 1–16 targets")
        targets = []
        endpoints, identities = set(), set()
        for item in items:
            t = Target(**item)
            if t.kind not in ("usb", "wifi") or not isinstance(t.port, str) or not t.port:
                raise ValueError("Invalid target")
            if not isinstance(t.serial, str) or not isinstance(t.name, str):
                raise ValueError("Invalid identity")
            if t.kind == "usb":
                if not t.serial or type(t.pid) is not int or t.pid <= 0:
                    raise ValueError("USB target must have a stable hardware serial and product ID")
            else:
                address, port = t.port.rsplit(":", 1)
                ipaddress.IPv4Address(address)
                if not 1 <= int(port) <= 65535 or not 1 <= t.discovery <= 65535 or not t.name:
                    raise ValueError("Invalid Wi-Fi target")
            endpoint = (t.kind, t.port.casefold())
            identity = t.serial.casefold()
            if endpoint in endpoints or (identity and identity in identities):
                raise ValueError("Duplicate endpoint or physical board identity")
            endpoints.add(endpoint)
            if identity:
                identities.add(identity)
            targets.append(t)
        return targets
    except (TypeError, KeyError, AttributeError, ValueError) as exc:
        raise ValueError(f"Invalid targets: {exc}") from exc

def usb_port(target, ports=None):
    ports = list_ports.comports() if ports is None else ports
    matches = [p for p in ports if p.vid == 0x2341 and p.pid == target.pid
               and (p.serial_number or "").casefold() == target.serial.casefold()]
    if len(matches) != 1:
        raise ConnectionError("USB serial missing or ambiguous")
    return matches[0].device

def verify_wifi(target):
    address, port = target.port.rsplit(":", 1)
    board = verified_board(address, int(port), target.discovery)
    if board.name != target.name or board.board_id.casefold() != target.serial.casefold():
        raise PairingRejected("Discovered board identity changed; rescan and select explicitly")
    return board

def payload_for(frame, local_ip=None):
    # Preserve all 73 legacy fields. The route IP field is index 23.
    if local_ip:
        fields = frame.split(b"|")
        fields[23] = clean_field(local_ip, 18).encode("ascii", errors="replace")
        frame = b"|".join(fields)
    return frame

def kernel_frame():
    if sys.platform != "linux":
        return b""
    return ("KERNEL|" + clean_field(platform.release(), 64) + "\n").encode("ascii", errors="replace")

class Frames:
    def __init__(self):
        self.lock = threading.Lock()
        self.frame = None

    def put(self, value):
        with self.lock:
            self.frame = value

    def get(self):
        with self.lock:
            return self.frame

def _run_multi(targets, sampler, config, stop, interval, service_mode=False):
    from .sender import packet
    from .extras import Extras
    extras = Extras(config, stop)
    frames = Frames()
    metadata = kernel_frame()
    print_lock = threading.Lock()

    def report(index, state, detail=""):
        with print_lock:
            print("TARGET|" + json.dumps({"index": index, "state": state, "detail": detail}), flush=True)

    def stream(index, target, write, ip=None):
        count = 0
        while not stop.is_set():
            frame = frames.get()
            if frame is not None:
                telemetry, qbt = frame
                payload = payload_for(telemetry, ip)
                write(payload)
                write(qbt)
                count += 1
                # Old firmware ignores this independent short line; never alter
                # the fixed telemetry field count. Send metadata at most every 10 frames.
                if metadata and (count == 1 or count % 10 == 0):
                    write(metadata)
                if count == 1 or count % 10 == 0:
                    report(index, "Sending", f"{count} frames written")
            stop.wait(interval)

    def worker(index, target):
        while not stop.is_set():
            try:
                report(index, "Connecting")
                if target.kind == "usb":
                    port = usb_port(target)
                    kwargs = {"exclusive": True} if sys.platform == "linux" else {}
                    with serial.Serial(port, 115200, timeout=0.5, write_timeout=2, **kwargs) as board:
                        if stop.wait(2):
                            break
                        def write(data):
                            if board.write(data) != len(data):
                                raise OSError("Incomplete USB write")
                        stream(index, target, write)
                else:
                    board = verify_wifi(target)
                    if stop.is_set():
                        break
                    with socket.create_connection((board.address, board.tcp_port), timeout=3) as sock:
                        if assignment(board, local_ip=sock.getsockname()[0]) != "This PC":
                            raise PairingRejected("TCP route no longer matches assignment")
                        ip = pair_socket(sock)
                        stream(index, target, sock.sendall, ip)
            except PairingRejected as exc:
                report(index, "Blocked", str(exc))
                return
            except (OSError, serial.SerialException) as exc:
                report(index, "Retrying", str(exc))
                stop.wait(3)
        report(index, "Stopped")

    def linux_free():
        return service_mode or sys.platform != "linux" or service_state()[0] in ("inactive", "failed")

    if not linux_free():
        print("Linux service is not inactive; preview sender refused.", flush=True)
        return 1
    threads = [threading.Thread(target=worker, args=(i, t), daemon=True) for i, t in enumerate(targets)]
    try:
        extras.start()
        for thread in threads:
            thread.start()
        next_guard = 0
        while not stop.is_set() and any(t.is_alive() for t in threads):
            now = time.monotonic()
            if now >= next_guard:
                if not linux_free():
                    print("Local Linux service became active or unavailable; stopping preview sender.", flush=True)
                    return 1
                next_guard = now + 3
            battery, qbt = extras.snapshot()
            frames.put((packet(sampler.sample(), config, battery=battery), qbt))
            stop.wait(interval)
        all_blocked = not stop.is_set() and not any(t.is_alive() for t in threads)
    except KeyboardInterrupt:
        all_blocked = False
    finally:
        stop.set()
        deadline = time.monotonic() + 4
        for thread in threads:
            thread.join(timeout=max(0, deadline - time.monotonic()))
    # If every worker blocked on a changed board identity, do not silently
    # claim a healthy service. Systemd will report the failure.
    return 1 if all_blocked else 0

def run_multi(targets, sampler, config, stop, interval, service_mode=False):
    """Use the existing Linux sender lock without truncating another process's lock."""
    if sys.platform != "linux":
        return _run_multi(targets, sampler, config, stop, interval, service_mode)
    import fcntl
    import stat
    fd = None
    try:
        fd = os.open("/tmp/universal_arduino_monitor.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("Legacy lock is not a regular file")
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if fd is not None:
            os.close(fd)
        print(f"Cannot acquire legacy sender lock: {exc}. Stop other senders first.", flush=True)
        return 1
    try:
        return _run_multi(targets, sampler, config, stop, interval, service_mode)
    finally:
        os.close(fd)
