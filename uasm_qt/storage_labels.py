"""Compact volume and physical disk rows. Linux lsblk inventory is cached."""
from __future__ import annotations
import json
import subprocess
import sys
import time
from .protocol import clean_field

_cache = (0.0, [])

def linux_disks():
    global _cache
    now = time.monotonic()
    if _cache[0] and now - _cache[0] < 10:
        return _cache[1]
    disks = []
    try:
        result = subprocess.run(["lsblk", "-J", "-b", "-d", "-o", "NAME,TYPE,MODEL,SIZE"],
                                capture_output=True, text=True, timeout=2)
        if result.returncode == 0:
            disks = [item for item in json.loads(result.stdout).get("blockdevices", [])
                     if item.get("type") == "disk" and str(item.get("model") or "").strip()]
    except (OSError, ValueError, TypeError, AttributeError, subprocess.TimeoutExpired):
        pass
    _cache = (now, disks)
    return disks

def size_label(size):
    try:
        size = int(size)
        if size <= 0:
            return ""
        # Manufacturer-style decimal capacity for physical disk models.
        return f"{size/10**12:.2g}TB" if size >= 10**12 else f"{size/10**9:.0f}GB"
    except (TypeError, ValueError):
        return ""

def storage_lines(mounts, physical=None):
    # Keep the meaningful mount aliases and percentages distinct from physical
    # capacity. Don't describe a partition's usage as whole-disk utilization.
    visible = [(mount, percent) for mount, _, _, _, percent in mounts
               if not mount.startswith(("/run/credentials/", "/var/lib/flatpak/", "/sys/", "/proc/", "/dev/"))]
    def priority(row):
        mount = row[0]
        return (0 if mount == "/" else 1 if mount == "/home" else 3 if mount.startswith("/boot") else 2, mount)
    volumes = []
    for mount, percent in sorted(visible, key=priority):
        label = mount
        suffix = f" {percent:.0f}%"
        volumes.append(clean_field(label, 30-len(suffix)) + suffix)
    if physical is None:
        physical = linux_disks() if sys.platform == "linux" else []
    models = []
    for disk in physical:
        suffix = " " + size_label(disk.get("size"))
        label = clean_field(disk.get("model"), 30-len(suffix))
        models.append((label + suffix).strip())
    # Reserve a separate heading and up to two model rows when volumes compete
    # for the fixed eight slots. With fewer volumes, show more physical drives.
    if models:
        model_slots = min(len(models), max(2, 7 - len(volumes)))
        lines = volumes[:7-model_slots] + ["Physical drives:"] + models[:model_slots]
    else:
        lines = volumes[:8]
    return (lines + ["--"] * 8)[:8]
