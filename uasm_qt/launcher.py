"""Explicit per-user shortcut installation; never installs or changes a service."""
from __future__ import annotations
import os
from pathlib import Path
import shutil
import subprocess
import sys

from .backend import ROOT

def desktop_quote(value):
    # Desktop Entry Exec uses its own quoting, not shell quoting. Percent
    # signs are literal only when doubled; backslash escaping has two layers.
    value = str(value)
    if "\n" in value or "\r" in value:
        raise ValueError("Unsupported newline in launcher path")
    value = value.replace("%", "%%").replace("\\", "\\\\\\\\")
    for char in ('"', '$', chr(96)):
        value = value.replace(char, "\\\\" + char)
    return '"' + value + '"'

def install_linux(root=ROOT, data_home=None):
    root = Path(root).resolve()
    home = Path(data_home or os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    menu = home / "applications"
    menu.mkdir(parents=True, exist_ok=True)
    icon = root / "uasm_qt/uasm.svg"
    if not (root / "uasm").is_file() or not icon.is_file():
        raise ValueError("Qt launcher or icon missing")
    destination = menu / "uasm-qt.desktop"
    destination.write_text(
        "[Desktop Entry]\nType=Application\nName=UASM Qt Control Center\n"
        f"Exec={desktop_quote(root / 'uasm')} gui\n"
        f"Icon={str(icon).replace(chr(92), chr(92)*2)}\n"
        "Terminal=false\nCategories=System;Monitor;\nStartupNotify=true\n",
        encoding="utf-8")
    return str(destination)

def install_windows(root=ROOT):
    root = Path(root).resolve()
    ps = shutil.which("powershell.exe")
    if not ps:
        raise OSError("Windows PowerShell unavailable")
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    target = pythonw if pythonw.exists() else python
    env = os.environ.copy()
    env["UASM_SHORTCUT_TARGET"] = str(target)
    env["UASM_SHORTCUT_ROOT"] = str(root)
    icon = root / "uasm_qt/uasm.svg"
    # Generate a local Windows icon if Qt's image encoder supports ICO.
    icon_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "RayCo" / "UASM"
    icon_dir.mkdir(parents=True, exist_ok=True)
    ico = icon_dir / "uasm-qt.ico"
    try:
        from PySide6.QtGui import QImage
        image = QImage(str(icon))
        if not image.isNull() and image.save(str(ico), "ICO"):
            env["UASM_SHORTCUT_ICON"] = str(ico)
        else:
            env["UASM_SHORTCUT_ICON"] = str(target)
    except (ImportError, OSError):
        env["UASM_SHORTCUT_ICON"] = str(target)
    script = (
        "$ErrorActionPreference='Stop'; "
        "$dir=[Environment]::GetFolderPath('Programs'); "
        "$path=Join-Path $dir 'UASM Qt Control Center.lnk'; "
        "$shell=New-Object -ComObject WScript.Shell; "
        "$s=$shell.CreateShortcut($path); "
        "$s.TargetPath=$env:UASM_SHORTCUT_TARGET; "
        "$s.Arguments='-m uasm_qt'; "
        "$s.WorkingDirectory=$env:UASM_SHORTCUT_ROOT; "
        "$s.IconLocation=$env:UASM_SHORTCUT_ICON; "
        "$s.Save(); Write-Output $path"
    )
    result = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", script],
                            env=env, capture_output=True, text=True, timeout=15, check=True)
    return result.stdout.strip()

def install_shortcut(root=ROOT):
    if sys.platform == "linux":
        return install_linux(root)
    if sys.platform == "win32":
        return install_windows(root)
    raise ValueError("Shortcut installation is available on Linux and Windows.")

if __name__ == "__main__":
    print(install_shortcut())
