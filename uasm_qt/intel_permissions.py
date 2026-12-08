"""Read-only Intel PMU diagnostic and tightly scoped, user-confirmed repair."""
import os
from pathlib import Path
import subprocess
import shutil
from .service_auth import terminal_exec

INTEL_TOP = Path("/usr/bin/intel_gpu_top")

def capability_status():
    tool = shutil.which("getcap")
    if not INTEL_TOP.is_file():
        return "intel_gpu_top not installed in /usr/bin"
    if not tool:
        return "getcap unavailable"
    try:
        result = subprocess.run([tool, str(INTEL_TOP)], capture_output=True, text=True, timeout=2)
        if result.returncode:
            return "Could not read capabilities: " + result.stderr.strip()
        return result.stdout.strip() or "No file capabilities assigned"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return str(exc)

def repair_command():
    # Only the distro binary, not arbitrary files in PATH. Never silently
    # replace existing file capabilities or lower global perf restrictions.
    if not INTEL_TOP.is_file() or INTEL_TOP.is_symlink():
        raise ValueError("Expected a regular /usr/bin/intel_gpu_top executable.")
    info = INTEL_TOP.stat()
    if info.st_uid != 0 or info.st_mode & 0o022:
        raise ValueError("Intel executable is not a protected root-owned system file.")
    status = capability_status()
    if status != "No file capabilities assigned":
        raise ValueError(f"Existing or unreadable capability state: {status}. No change made.")
    setcap = next((str(p) for p in map(Path, ("/usr/sbin/setcap", "/usr/bin/setcap")) if p.is_file()), None)
    if not setcap:
        raise ValueError("setcap missing. Install the distribution's libcap utilities.")
    cmd = terminal_exec(["/usr/bin/sudo", setcap, "cap_perfmon=ep", str(INTEL_TOP)])
    if not cmd:
        raise ValueError("No supported terminal found. Run sudo setcap cap_perfmon=ep /usr/bin/intel_gpu_top manually.")
    return cmd
