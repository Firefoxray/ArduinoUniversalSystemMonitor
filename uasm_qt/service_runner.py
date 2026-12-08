"""Headless v13 sender for the installed Linux service. No Qt dependency."""
from __future__ import annotations
import json
import os
import signal
import sys
import tempfile
import threading
from dataclasses import asdict
from pathlib import Path
from .backend import ROOT, ConfigStore, TelemetrySampler
from .multi_sender import parse_targets, run_multi

def target_path(root=ROOT):
    return Path(root) / "config" / "preview_targets.local.json"

def load_targets(root=ROOT):
    return parse_targets(target_path(root).read_text(encoding="utf-8"))

def save_targets(raw, root=ROOT):
    targets = parse_targets(raw)
    # A boot service has no confirmation dialog. Legacy Wi-Fi must be
    # reflashed to establish a stable identity before persistent selection.
    if any(t.kind == "wifi" and not t.serial for t in targets):
        raise ValueError("Reflash legacy Wi-Fi boards before adding them to the boot service.")
    path = target_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as stream:
            temporary = stream.name
            if os.name == "posix":
                os.chmod(temporary, 0o600)
            json.dump([asdict(t) for t in targets], stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary:
            os.unlink(temporary)
    return targets

def main():
    if sys.platform != "linux" or os.geteuid() == 0:
        print("The v13 service requires an unprivileged Linux user.", file=sys.stderr)
        return 1
    try:
        targets = load_targets()
        if any(t.kind == "wifi" and not t.serial for t in targets):
            raise ValueError("Legacy Wi-Fi identity missing")
        config = ConfigStore().load()
    except (OSError, ValueError) as exc:
        print(f"Service configuration error: {exc}", file=sys.stderr)
        return 1
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    print(f"UASM v13 service: {len(targets)} configured target(s)", flush=True)
    return run_multi(targets, TelemetrySampler(), config, stop, 1.0, service_mode=True)

if __name__ == "__main__":
    raise SystemExit(main())
