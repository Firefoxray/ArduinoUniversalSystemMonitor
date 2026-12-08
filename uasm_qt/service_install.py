"""Explicit local migration of the existing Linux systemd unit using a drop-in.

Run this as the existing service user, never via sudo. Only fixed system
commands receive elevated privileges; the sender itself remains unprivileged.
"""
from __future__ import annotations
import argparse
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

# Allow a desktop terminal to invoke this script by absolute path.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from uasm_qt.backend import ROOT, ConfigStore, ConfigError
from uasm_qt.service_runner import load_targets

UNIT = "arduino-monitor.service"
SYSTEMCTL = "/usr/bin/systemctl"
DROPIN = Path("/etc/systemd/system/arduino-monitor.service.d/90-uasm-v13.conf")
MARKER = "# UASM v13 migration"
# Fedora ships this service-wide timeout policy. Preserve it; it is not
# a monitor-specific customization. Unknown paths still require review.
ALLOWED_VENDOR_DROPINS = frozenset({"/usr/lib/systemd/system/service.d/10-timeout-abort.conf"})

def conflicting_dropins(value):
    return [path for path in value.split() if path not in ALLOWED_VENDOR_DROPINS]

def command(*args, capture=False, check=True):
    return subprocess.run(args, text=True, capture_output=capture, check=check)

def show(prop):
    return command(SYSTEMCTL, "show", UNIT, "--property=" + prop, "--value", capture=True).stdout.strip()

def state(action):
    return command(SYSTEMCTL, action, UNIT, capture=True, check=False).stdout.strip()

def privileged(*args):
    command("/usr/bin/sudo", *args)

def control(*args):
    privileged(SYSTEMCTL, *args)

def installed_here(root=ROOT):
    try:
        contents = DROPIN.read_text(encoding="utf-8")
        return contents.startswith(MARKER + "\n") and any(
            f"WorkingDirectory={value}\n" in contents for value in (working_directory(root), quote(root))
        )
    except OSError:
        return False

def quote(value):
    value = str(value)
    if any(ch in value for ch in "\r\n\0"):
        raise ValueError("Invalid service path")
    # Systemd performs specifier and environment expansion in ExecStart.
    return json.dumps(value.replace("%", "%%").replace("$", "$$"), ensure_ascii=False)

def working_directory(value):
    # WorkingDirectory is a single path, not an ExecStart argument list.
    # Literal double quotes around the path make it non-absolute in systemd.
    value = str(value)
    if not value.startswith("/") or value != value.rstrip() or any(c in value for c in "\r\n\0\\"):
        raise ValueError("Unsupported working directory path")
    return value.replace("%", "%%")


def failure_details():
    """Capture failure diagnostics before rollback removes the failed unit."""
    details = []
    for args in (
        (SYSTEMCTL, "status", UNIT, "--no-pager", "--full"),
        ("/usr/bin/journalctl", "-u", UNIT, "-n", "25", "--no-pager", "-o", "short-precise"),
    ):
        try:
            result = subprocess.run(args, capture_output=True, text=True, timeout=5, check=False)
            details.append((result.stdout or result.stderr or "").strip()[-6000:])
        except (OSError, subprocess.TimeoutExpired) as exc:
            details.append(str(exc))
    return "\n".join(filter(None, details))


def render_dropin(root, python, enabled, active):
    if enabled not in ("enabled", "disabled") or active not in ("active", "inactive", "failed"):
        raise ValueError("Unsupported original service state")
    return (f"{MARKER}\n# original-enabled={enabled}\n# original-active={active}\n"
            "[Service]\nExecStart=\n"
            f"ExecStart={quote(python)} -u -m uasm_qt.service_runner\n"
            f"WorkingDirectory={working_directory(root)}\nRestart=on-failure\nRestartSec=5\n")

def require_user():
    if sys.platform != "linux" or os.geteuid() == 0:
        raise ValueError("Run as your normal Linux user, not sudo.")
    import pwd
    user = show("User")
    if user != pwd.getpwuid(os.getuid()).pw_name:
        raise ValueError(f"The installed unit runs as {user or 'root/default'}, not your account; migration refused.")
    if show("LoadState") != "loaded":
        raise ValueError("Existing monitor service is not loaded.")

def restore(enabled, active):
    # Only our named override is removed; original unit stays in place.
    control("stop", UNIT)
    privileged("/usr/bin/rm", "-f", str(DROPIN))
    control("daemon-reload")
    control("enable" if enabled == "enabled" else "disable", UNIT)
    if active == "active":
        control("start", UNIT)

def migrate():
    require_user()
    if DROPIN.exists() or DROPIN.is_symlink():
        raise ValueError("A v13 override already exists. Use rollback or restart the service.")
    dropins = conflicting_dropins(show("DropInPaths"))
    if dropins:
        raise ValueError(f"Existing unit overrides found: {' '.join(dropins)}. Inspect systemctl cat before migrating.")
    exec_start = show("ExecStart")
    if "UniversalArduinoMonitor.py" not in exec_start:
        raise ValueError(f"Existing unit does not match the expected legacy sender: {exec_start}")
    targets = load_targets()
    if any(t.kind == "wifi" and not t.serial for t in targets):
        raise ValueError("Persistent Wi-Fi targets require new board identities.")
    ConfigStore().load()
    enabled, active = state("is-enabled"), state("is-active")
    python = Path(sys.executable).absolute()
    content = render_dropin(ROOT, python, enabled, active)
    # Verify the interpreter can load the headless sender before stopping anything.
    command(str(python), "-c", "import uasm_qt.service_runner", capture=True)
    print(f"Switching {UNIT} to v13, {len(targets)} target(s). Original unit is preserved.", flush=True)
    privileged("-v")
    changed = False
    stopped = False
    try:
        control("stop", UNIT)
        stopped = True
        with tempfile.TemporaryDirectory(prefix="uasm-service-") as directory:
            source = Path(directory) / "override.conf"
            source.write_text(content, encoding="utf-8")
            privileged("/usr/bin/install", "-D", "-m", "0644", str(source), str(DROPIN))
        changed = True
        control("daemon-reload")
        if "uasm_qt.service_runner" not in show("ExecStart"):
            raise RuntimeError("Systemd did not load the v13 command.")
        control("enable", UNIT)
        control("start", UNIT)
        time.sleep(3)
        if state("is-active") != "active" or "uasm_qt.service_runner" not in show("ExecStart"):
            raise RuntimeError("New sender did not remain active.")
        print("v13 monitor service active and enabled. Check its journal and your display.")
    except Exception as original:
        details = failure_details() if changed else ""
        try:
            if changed or installed_here():
                restore(enabled, active)
                print("Original service configuration restored.", file=sys.stderr)
            elif stopped and active == "active":
                control("start", UNIT)
        except Exception as exc:
            print(f"Automatic rollback failed: {exc}. Inspect systemctl status and the override.", file=sys.stderr)
        if details:
            raise RuntimeError(f"{original}\n\nService diagnostics before rollback:\n{details}") from original
        raise

def rollback():
    require_user()
    if not installed_here():
        raise ValueError("No migration override for this checkout; nothing removed.")
    content = DROPIN.read_text(encoding="utf-8")
    saved = dict(line[2:].split("=",1) for line in content.splitlines() if line.startswith("# original-"))
    enabled, active = saved.get("original-enabled"), saved.get("original-active")
    if enabled not in ("enabled", "disabled") or active not in ("active", "inactive", "failed"):
        raise ValueError("Original state is missing; manual inspection required.")
    privileged("-v")
    restore(enabled, active)
    print("Legacy sender restored to its original enabled/running policy.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("migrate", "rollback"))
    parser.add_argument("--report-file", type=Path, help="Optional local result file for the Qt caller")
    args = parser.parse_args()
    os.chdir(ROOT)
    code, message = 0, "Migration completed." if args.action == "migrate" else "Legacy service restored."
    try:
        (migrate if args.action == "migrate" else rollback)()
    except (OSError, ValueError, RuntimeError, ConfigError, subprocess.SubprocessError) as exc:
        code, message = 1, f"Service migration failed: {exc}"
        if isinstance(exc, subprocess.CalledProcessError):
            message += "\n" + (exc.stderr or exc.stdout or "").strip()
        print(message, file=sys.stderr)
    if args.report_file is not None:
        try:
            args.report_file.write_text(json.dumps({"code": code, "message": message}), encoding="utf-8")
        except OSError as exc:
            print(f"Could not write migration report: {exc}", file=sys.stderr)
            return 1
    return code

if __name__ == "__main__":
    raise SystemExit(main())
