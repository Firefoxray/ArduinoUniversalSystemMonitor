"""Build fixed, interactive local systemd commands without storing credentials."""
import shutil

UNIT = "arduino-monitor.service"
SYSTEMCTL = "/usr/bin/systemctl"
SUDO = "/usr/bin/sudo"


def service_command(verb):
    if verb not in ("start", "stop"):
        raise ValueError("Unsupported service action")
    return [SYSTEMCTL, verb, UNIT]


def terminal_command(verb, which=shutil.which):
    return terminal_exec([SUDO, *service_command(verb)], which)


def terminal_exec(command, which=shutil.which):
    for terminal, flags in (
        ("konsole", ["--nofork", "-e"]),
        ("gnome-terminal", ["--wait", "--"]),
        ("xfce4-terminal", ["--disable-server", "-x"]),
        ("xterm", ["-e"]),
    ):
        executable = which(terminal)
        if executable:
            return executable, flags + command
    return None


def service_reached(verb, active):
    if verb == "start":
        return active == "active"
    if verb == "stop":
        return active in ("inactive", "failed")
    return False
