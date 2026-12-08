"""Display-compatible host formatting without altering the legacy wire layout."""
from functools import lru_cache
import math
import platform
import re
import sys

@lru_cache(maxsize=1)
def os_label():
    if sys.platform == "win32":
        return "Windows"
    if sys.platform == "linux":
        try:
            release = platform.freedesktop_os_release()
            name = release.get("PRETTY_NAME") or " ".join(
                (release.get("NAME", "Linux"), release.get("VERSION_ID", "")))
            name = re.sub(r"\s*\([^)]*\)", "", name).strip()
            if name.lower().startswith("fedora linux"):
                match = re.search(r"fedora linux\s+(\d+)", name, re.I)
                return f"Fedora Linux {match.group(1)}" if match else "Fedora Linux"
            return name or "Linux"
        except (OSError, ValueError):
            return "Linux"
    return platform.system() or "Unknown"

def uptime_label(seconds):
    days, rest = divmod(max(0, int(seconds)), 86400)
    hours, rest = divmod(rest, 3600)
    return f"{days}d {hours}h" if days else f"{hours}h {rest // 60}m"

def frequency_label(mhz):
    if mhz is None or not math.isfinite(mhz) or mhz <= 0:
        return "N/A"
    return f"{mhz / 1000:.2f} GHz" if mhz >= 1000 else f"{mhz:.0f} MHz"

def gpu_label(name):
    name = str(name).strip()
    # lspci typically places the recognizable marketing name inside brackets.
    vendor = "Intel" if "intel" in name.casefold() else "AMD" if any(v in name.casefold() for v in ("amd", "advanced micro devices")) else "NVIDIA" if "nvidia" in name.casefold() else ""
    for bracket in re.findall(r"\[([^\]]+)\]", name):
        if any(token in bracket.casefold() for token in ("iris", "uhd", "arc", "radeon", "geforce", "rtx", "gtx", "vega")):
            name = bracket
            break
    name = re.sub(r"\(rev [^)]+\)", "", name, flags=re.I)
    name = re.sub(r"Advanced Micro Devices, Inc\.|Intel Corporation|NVIDIA Corporation|\[AMD/ATI\]|\[AMD\]", "", name, flags=re.I)
    name = " ".join(name.split()).strip(" -")
    if vendor and not name.casefold().startswith(vendor.casefold()):
        name = f"{vendor} {name}"
    return name.strip() or "GPU unavailable"
