"""Best-effort Linux hardware telemetry for the Qt preview.

No sensors are synthesized: missing data is represented by None. One expensive
GPU/process poll is cached by the caller, never run on every frame.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import shutil
import json
import re
from functools import lru_cache
from .formatting import gpu_label
import subprocess
import time
import psutil


@dataclass(frozen=True)
class GPU:
    name: str = "Unavailable"
    load: float | None = None
    temperature: float | None = None
    vram_used: int | None = None
    vram_total: int | None = None
    source: str = "No supported GPU telemetry"
    clock_mhz: float | None = None


@dataclass(frozen=True)
class ProcessRow:
    name: str
    cpu: float
    memory: float


def _number(path: Path) -> int | None:
    try:
        return int(path.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None


def _amd_cards(drm_root: Path = Path("/sys/class/drm")):
    """Return actual AMD render cards, excluding connectors and non-GPU entries."""
    cards = []
    for card in drm_root.glob("card[0-9]*"):
        if not card.name[4:].isdigit():
            continue
        device = card / "device"
        try:
            vendor = (device / "vendor").read_text().strip().lower()
        except OSError:
            continue
        if vendor == "0x1002":
            cards.append(card)
    return cards


def amd_clock(device):
    try:
        for line in (device / "pp_dpm_sclk").read_text().splitlines():
            if "*" in line:
                match = re.search(r"(\d+(?:\.\d+)?)\s*MHz", line, re.I)
                if match:
                    return float(match.group(1))
    except OSError:
        pass
    return None


def gpu_amd(drm_root: Path = Path("/sys/class/drm")) -> GPU | None:
    cards = _amd_cards(drm_root)
    if not cards:
        return None
    # If multiple GPUs exist, favor the boot VGA or the larger VRAM board.
    def score(card: Path) -> tuple[int, int]:
        return (_number(card / "device/boot_vga") or 0, _number(card / "device/mem_info_vram_total") or 0)
    card = max(cards, key=score)
    device = card / "device"
    busy = _number(device / "gpu_busy_percent")
    used = _number(device / "mem_info_vram_used")
    total = _number(device / "mem_info_vram_total")
    temp = None
    for path in sorted(device.glob("hwmon/hwmon*/temp1_input")):
        milli = _number(path)
        if milli is not None and 0 <= milli <= 150000:
            temp = milli / 1000
            break
    name = "AMD Radeon GPU"
    try:
        text = (device / "product_name").read_text().strip()
        if text:
            name = text
    except OSError:
        pass
    return GPU(
        name=name,
        load=float(busy) if busy is not None and 0 <= busy <= 100 else None,
        temperature=temp,
        vram_used=used,
        vram_total=total,
        source=f"amdgpu sysfs · {card.name}",
        clock_mhz=amd_clock(device),
    )


def gpu_nvidia() -> GPU | None:
    if not shutil.which("nvidia-smi"):
        return None
    try:
        run = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total,clocks.current.graphics",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=1.5, check=False,
        )
        if run.returncode != 0 or not run.stdout.strip():
            return None
        name, usage, temperature, mem_used, mem_total, clock = [
            part.strip() for part in run.stdout.splitlines()[0].split(",", 5)
        ]
        def number(value: str) -> float | None:
            try:
                return float(value)
            except ValueError:
                return None
        load, temp = number(usage), number(temperature)
        used, total = number(mem_used), number(mem_total)
        return GPU(
            name=name, load=load, temperature=temp,
            vram_used=int(used * 1048576) if used is not None else None,
            vram_total=int(total * 1048576) if total is not None else None,
            source="nvidia-smi", clock_mhz=number(clock),
        )
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def intel_busy(output):
    """Use the newest complete engine object, not client or cumulative counters."""
    if isinstance(output, bytes):
        output = output.decode("utf-8", errors="replace")
    decoder = json.JSONDecoder()
    latest = None
    for match in re.finditer(r'"engines"\s*:\s*', output or ""):
        try:
            engines, _ = decoder.raw_decode(output, match.end())
        except ValueError:
            continue
        if not isinstance(engines, dict):
            continue
        values = [engine.get("busy") for engine in engines.values() if isinstance(engine, dict)]
        valid = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 100]
        if valid:
            latest = float(max(valid))
    return latest


@lru_cache(maxsize=8)
def intel_name(pci):
    if shutil.which("lspci"):
        try:
            result = subprocess.run(["lspci", "-s", pci], capture_output=True, text=True, timeout=0.5)
            if result.returncode == 0 and ": " in result.stdout:
                return gpu_label(result.stdout.strip().split(": ", 1)[1])
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "Intel Graphics"


_intel_retry_after = {}


def gpu_intel(drm_root: Path = Path("/sys/class/drm")) -> GPU | None:
    cards = []
    for card in drm_root.glob("card[0-9]*"):
        if not card.name[4:].isdigit():
            continue
        try:
            if (card / "device/vendor").read_text().strip().lower() == "0x8086":
                cards.append(card)
        except OSError:
            continue
    if not cards:
        return None
    card = max(cards, key=lambda c: _number(c / "device/boot_vga") or 0)
    device = card / "device"
    name = intel_name(device.resolve().name)
    load = _number(device / "gpu_busy_percent")
    source = f"Intel DRM · {card.name}"
    if load is None or not 0 <= load <= 100:
        load = None
        cli = shutil.which("intel_gpu_top")
        source = "Intel DRM · intel_gpu_top missing" if not cli else "Intel DRM · GPU counters unavailable"
        if cli and time.monotonic() >= _intel_retry_after.get(str(card), 0):
            try:
                result = subprocess.run([cli, "-J", "-s", "250", "-d", f"drm:/dev/dri/{card.name}", "-o", "-"],
                                        capture_output=True, timeout=1.2)
                load = intel_busy(result.stdout)
                if load is None and b"Permission denied" in result.stderr:
                    source = "Intel DRM · PMU permission denied; see Diagnostics"
            except subprocess.TimeoutExpired as exc:
                load = intel_busy(exc.stdout)
            except OSError:
                pass
            if load is None:
                _intel_retry_after[str(card)] = time.monotonic() + 30
            else:
                _intel_retry_after.pop(str(card), None)
        if load is not None:
            source = "intel_gpu_top · busiest engine"
    temp = None
    for path in sorted(device.glob("hwmon/hwmon*/temp1_input")):
        value = _number(path)
        if value is not None and 0 <= value <= 150000:
            temp = value / 1000
            break
    clock = next((value for path in (card / "gt_cur_freq_mhz", device / "gt_cur_freq_mhz", device / "gt/gt0/rps_cur_freq_mhz") if (value := _number(path)) is not None), None)
    # Iris uses shared memory; report only real dedicated local-memory counters.
    return GPU(name=name, load=load, temperature=temp,
               vram_used=_number(device / "mem_info_vram_used"),
               vram_total=_number(device / "mem_info_vram_total"), source=source, clock_mhz=clock)


def read_gpu() -> GPU:
    return gpu_amd() or gpu_nvidia() or gpu_intel() or GPU()


def top_processes(limit: int = 6) -> tuple[ProcessRow, ...]:
    rows: list[ProcessRow] = []
    logical_cpus = max(1, psutil.cpu_count() or 1)
    for process in psutil.process_iter(["name", "memory_percent"]):
        try:
            # Nonblocking; first poll initializes per-process CPU delta.
            name = str(process.info.get("name") or process.pid)
            if process.pid == 0 or name.casefold() in {"system idle process", "idle"}:
                continue
            cpu = min(100.0, max(0.0, process.cpu_percent(interval=None) / logical_cpus))
            ram = float(process.info.get("memory_percent") or 0)
            if cpu or ram:
                rows.append(ProcessRow(name, cpu, ram))
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            continue
    rows.sort(key=lambda row: (row.cpu, row.memory), reverse=True)
    return tuple(rows[:limit])


def uptime_seconds() -> int:
    return max(0, int(time.time() - psutil.boot_time()))
