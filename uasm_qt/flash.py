"""Single-board Arduino CLI staging. Never modifies repository sketches or local headers."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import ipaddress
import os
import re
import shutil
import tempfile

from serial.tools import list_ports


class FlashError(ValueError):
    pass


FAMILIES = {0x1002: "UNO R4 WiFi", 0x0043: "UNO R3", 0x0042: "Mega 2560"}
SKETCHES = {
    ("UNO R4 WiFi", "3.5"): ("R4_WIFI35", "arduino:renesas_uno:unor4wifi"),
    ("UNO R3", "2.8"): ("R3_MonitorScreen28", "arduino:avr:uno"),
    ("UNO R3", "3.5"): ("R3_MonitorScreen35", "arduino:avr:uno"),
    ("Mega 2560", "2.8"): ("R3_MEGA_MonitorScreen28", "arduino:avr:mega:cpu=atmega2560"),
    ("Mega 2560", "3.5"): ("R3_MEGA_MonitorScreen35", "arduino:avr:mega:cpu=atmega2560"),
}


@dataclass(frozen=True)
class Board:
    port: str
    family: str
    serial: str
    location: str
    pid: int


def boards():
    return sorted(
        [Board(p.device, FAMILIES[p.pid], p.serial_number or "", p.location or "", p.pid)
         for p in list_ports.comports() if p.vid == 0x2341 and p.pid in FAMILIES],
        key=lambda b: b.port,
    )


def validate_board(selected, current=None, single=True):
    """Refuse changed identities and ambiguous bootloader re-enumeration."""
    current = boards() if current is None else current
    if single and len(current) != 1:
        raise FlashError("For this preview, connect only the Arduino you intend to flash.")
    if selected not in current:
        raise FlashError("Selected board changed or disappeared; refresh and select it again.")
    return selected


def find_cli():
    path = shutil.which("arduino-cli")
    if path:
        return path
    filename = "arduino-cli.exe" if os.name == "nt" else "arduino-cli"
    for path in (Path.home() / ".local/bin" / filename, Path.home() / "bin" / filename):
        if path.is_file():
            return str(path)
    return None


def c_string(value):
    """C++ string literal, with byte escapes that cannot consume the next digit."""
    out = []
    for byte in value.encode("utf-8"):
        if byte in (34, 92):
            out.append("\\" + chr(byte))
        elif 32 <= byte <= 126:
            out.append(chr(byte))
        else:
            out.append(f"\\{byte:03o}")
    return '"' + "".join(out) + '"'


@dataclass(frozen=True)
class Settings:
    family: str
    screen: str
    rotation: int
    wifi: bool = False
    ssid: str = ""
    password: str = ""
    board_name: str = "R4_WIFI35"
    target_ip: str = ""
    target_name: str = ""
    tcp_port: int = 5000
    driver: str = "RM68140"
    inversion: int = -1
    touch: bool = True


def validate_settings(settings):
    if (settings.family, settings.screen) not in SKETCHES:
        raise FlashError("Unsupported board/screen combination.")
    if settings.driver not in ("RM68140", "HX8357D") or (settings.driver == "HX8357D" and settings.family != "UNO R4 WiFi"):
        raise FlashError("Unsupported TFT driver for this board.")
    if settings.inversion not in (-1, 0, 1):
        raise FlashError("Invalid color inversion setting.")
    if settings.rotation not in (1, 3):
        raise FlashError("Orientation must be Normal or Flipped.")
    if settings.wifi and settings.family != "UNO R4 WiFi":
        raise FlashError("Wi-Fi requires an UNO R4 WiFi.")
    if not settings.wifi:
        return
    if not settings.ssid or len(settings.ssid.encode("utf-8")) > 32 or any(ord(c) < 32 for c in settings.ssid):
        raise FlashError("Wi-Fi SSID must be 1–32 bytes and contain no control characters.")
    if settings.ssid == "YOUR_WIFI_SSID":
        raise FlashError("Enter the real Wi-Fi SSID.")
    size = len(settings.password.encode("utf-8"))
    if not (size == 0 or 8 <= size <= 63 or (size == 64 and re.fullmatch(r"[0-9a-fA-F]{64}", settings.password))):
        raise FlashError("Use a valid Wi-Fi password (8–63 bytes, or 64 hex characters), or blank for an open network.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", settings.board_name):
        raise FlashError("Use a unique board name, 1–32 letters, digits, underscores, dots or hyphens.")
    if not (settings.target_ip or settings.target_name):
        raise FlashError("Set a target computer IP or hostname. Automatic claiming is not enabled in this preview.")
    if settings.target_ip:
        try:
            addr = ipaddress.IPv4Address(settings.target_ip)
            if addr.is_unspecified or addr.is_multicast or addr.is_loopback:
                raise ValueError()
        except ValueError as exc:
            raise FlashError("Target IP must be a valid LAN IPv4 address.") from exc
    if settings.target_name and not re.fullmatch(r"[A-Za-z0-9_.-]{1,63}", settings.target_name):
        raise FlashError("Target hostname must be 1–63 letters, digits, underscores, dots or hyphens.")
    if not 1 <= settings.tcp_port <= 65535:
        raise FlashError("Invalid TCP port.")


def wifi_header(settings):
    # Placeholders disable Wi-Fi in existing firmware. No automatic reset of EEPROM.
    values = {
        "WIFI_SSID_VALUE": settings.ssid if settings.wifi else "YOUR_WIFI_SSID",
        "WIFI_PASS_VALUE": settings.password if settings.wifi else "YOUR_WIFI_PASSWORD",
        "WIFI_DEVICE_NAME_VALUE": settings.board_name if settings.wifi else "R4_WIFI35",
        "WIFI_TARGET_HOST_VALUE": settings.target_ip if settings.wifi else "",
        "WIFI_TARGET_HOSTNAME_VALUE": settings.target_name if settings.wifi else "",
    }
    return "#pragma once\n" + "".join(f"#define {key} {c_string(value)}\n" for key, value in values.items()) + f"#define WIFI_TCP_PORT_VALUE {settings.tcp_port if settings.wifi else 5000}\n"


class StagedFlash:
    def __init__(self, root, settings, board_id=""):
        validate_settings(settings)
        name, self.fqbn = SKETCHES[(settings.family, settings.screen)]
        self.temp = tempfile.TemporaryDirectory(prefix="uasm-flash-")
        try:
            directory = Path(self.temp.name)
            self.sketch = directory / name
            self.output = directory / "compiled"
            self.build = directory / "build"
            # Deliberately exclude inherited machine-specific settings. Flash only
            # the settings visible in this form and the sketch's default pages.
            shutil.copytree(Path(root) / name, self.sketch,
                            ignore=shutil.ignore_patterns("*.local.h", "build", "__pycache__"))
            self.output.mkdir()
            (self.sketch / "app_version.generated.h").write_text(
                '#pragma once\n#define APP_VERSION "v13.0-dev"\n', encoding="utf-8")
            (self.sketch / "display_config.local.h").write_text(
                f"#pragma once\n#define DISPLAY_ROTATION_VALUE {settings.rotation}\n"
                + ("#define UASM_TFT_HX8357D 1\n" if settings.driver == "HX8357D" else "")
                + (f"#define UASM_TFT_INVERT {settings.inversion}\n" if settings.inversion >= 0 else "")
                + f"#define UASM_TOUCH_ENABLED {int(settings.touch)}\n", encoding="utf-8")
            if settings.family == "UNO R4 WiFi":
                path = self.sketch / "wifi_config.local.h"
                identity = board_id if re.fullmatch(r"[A-Za-z0-9_.-]{1,63}", board_id or "") else ""
                path.write_text(wifi_header(settings) + f"#define UASM_BOARD_ID {c_string(identity)}\n", encoding="utf-8")
                if os.name == "posix":
                    path.chmod(0o600)
        except Exception:
            self.temp.cleanup()
            raise

    def compile_args(self):
        return ["compile", "--fqbn", self.fqbn, "--build-path", str(self.build), "--output-dir", str(self.output), str(self.sketch)]

    def upload_args(self, port):
        return ["upload", "--fqbn", self.fqbn, "--port", port, "--input-dir", str(self.output), str(self.sketch)]

    def close(self):
        self.temp.cleanup()


def prerequisite_commands(family, screen):
    _, fqbn = SKETCHES[(family, screen)]
    core = ":".join(fqbn.split(":")[:2])
    libs = ["DIYables TFT Touch Shield"] if screen == "3.5" else ["MCUFRIEND_kbv", "Adafruit GFX Library", "Adafruit TouchScreen"]
    return [["core", "update-index"], ["core", "install", core],
            ["lib", "update-index"], ["lib", "install", *libs]]
