# UASM v13.0 Qt migration

**Status: Qt development preview; NOT the v13.0 stable release yet.**
The main runtime and Arduino firmware remain on v12.1 while migration happens.

## Safest preview: separate Git worktree

Keep the v12.1 checkout and its running systemd service untouched:

~~~bash
cd ~/ArduinoUniversalSystemMonitor
git fetch origin
git worktree add -b v13-qt-preview ../ArduinoUniversalSystemMonitor-v13 origin/feature/v13-qt-control-center-foundation
cd ../ArduinoUniversalSystemMonitor-v13
sudo dnf install -y python3-pyside6 python3-psutil python3-pyserial
./uasm gui
# The standalone monitoring window:
./uasm dashboard
~~~

This preview checkout has its **own** ignored local config and does not change
the service running from the original v12.1 checkout. Do not assume that saving
Wi-Fi preferences in the worktree updates the live sender. Do not run the v13
updater/installer against your production service while testing the GUI.

## Run the preview on a graphical Linux desktop

~~~bash
cd ~/ArduinoUniversalSystemMonitor
# "uasm update" already creates .venv on existing installations.
# Fedora 44/45 (recommended distro packages):
sudo dnf install -y python3-pyside6 python3-psutil python3-pyserial
# Other distros may instead use:
# ./.venv/bin/python3 -m pip install -r requirements-qt.txt
./UniversalMonitorQt.sh
./UniversalMonitorQt.sh --dashboard-only
# The unified CLI also supports "uasm gui" / "uasm dashboard".
~~~

Keep the existing Java application installed during feature migration. Do not
install Qt on headless Fedora/Debian servers; their Python service and CLI do
not import the new GUI.

## Second pass — October 2026

- New graphite/slate theme with transparent labels (fixes dark text rectangles)
- Compact dashboard with CPU/GPU/RAM/VRAM, CPU/GPU temperatures, network, uptime,
  process table, and root storage; CPU/GPU graph with separate muted lines
- AMD Radeon GPU monitoring through amdgpu sysfs (works with Fedora's AMD stack)
  plus NVIDIA fallback using nvidia-smi; unsupported GPU fields display N/A
- Actual UNO R4 WiFi UDP discovery on port 5001 using firmware `UAM_DISCOVER`
  and `UAM_HERE|ip|port|name|target_host|target_hostname` response format.
  Scans run off-thread; selection fills fixed host/port, but does NOT save or
  change pairing without your explicit Save click.
- 'Found via UDP' != 'TCP endpoint reachable' != 'actively receiving stats'.
  True live sender transport status and firmware pairing still need integration.
- Telemetry probes run in a worker thread, and CPU/GPU/process readings are shared
  between the main app and the independent pop-out window.

For users testing in a separate Git worktree: the config shown belongs to the
preview checkout, not necessarily the original running systemd sender. Automatic
UDP discovery runs even when that preview has discovery disabled by default;
scanning is a read-only troubleshooting action, not a sender preference change.

## First working vertical slice

- Modern dark Qt Widgets Control Center with sidebar and native pop-out monitor
- One shared, lightweight psutil sampler (CPU/RAM/network/temperature/CPU history)
- Service status, filtered USB candidates, local mount capacity
- Local transport/Wi-Fi configuration editing and TCP endpoint reachability test
- Existing UASM doctor and systemd journal logs, launched without blocking the GUI
- Safe legacy Java launcher for flashing, TFT Arduino previews and page profiles

Wi-Fi config is written ONLY to the ignored
config/monitor_config.local.json with atomic replacement. Existing Wi-Fi
firmware credentials, shared config, page profiles and Arduino sketches are not
modified. Restart the sender service manually after changing connection settings.

## Windows native preview and headless Linux testing

Clone the feature branch into a separate Windows checkout, then run from PowerShell:

~~~powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-qt.txt
.\.venv\Scripts\python.exe -m uasm_qt
# Independent dashboard:
.\.venv\Scripts\python.exe -m uasm_qt --dashboard-only
~~~

This is a development preview with an opt-in Windows USB sender, not an installed Windows service. CPU, RAM, storage, network,
USB enumeration and R4 UDP discovery use cross-platform libraries. AMD GPU
and CPU temperature support on Windows still need native collectors; missing
data is shown as N/A. Windows does not invoke systemd, journalctl or the Linux
Java launcher from the GUI. Local configuration stays in the preview checkout.

On an existing Linux headless machine with psutil and pyserial installed,
run the following from the preview worktree (no Qt installation required):

~~~bash
python3 -m unittest discover -s tests -p 'test_qt_*.py' -v
python3 -m uasm_qt.probe
# Optional explicit Wi-Fi discovery:
python3 -m uasm_qt.probe --wifi
~~~

The probe reads telemetry and enumerates ports without opening them; the
optional discovery sends only a UDP query. It does not stop the production
sender, flash a board, install a service, or modify configuration.

## Windows USB sender and optional sensors (experimental)

On Windows, close any older PowerShell sender, open Overview, select the
Arduino USB port and use Start / Stop / Restart. Logs shows the managed
sender output. Closing Control Center stops its own sender only.
The same sender can also run independently in PowerShell:

~~~powershell
.\.venv\Scripts\python.exe -m uasm_qt.sender --serial COM3
~~~

Only the specified detected Arduino USB port is opened at 115200 baud. This
sends the existing 73-field v12.1 monitor packet, not firmware or pairing
commands. Stop with Ctrl+C. Successful serial writes are not display ACKs.
Battery, GPU clock and unsupported numeric fields retain legacy placeholder
values; this is not full feature parity. Wi-Fi sending remains unimplemented.
The preview does not install a Windows service or manage unrelated processes.

For Windows temperatures and AMD GPU metrics, run LibreHardwareMonitor and
enable its web server on loopback only (127.0.0.1, port 8085). The preview reads
its local data.json endpoint; no driver or web server is installed by UASM.
If loopback binding is unavailable, leave the server disabled rather than
exposing hardware control to the LAN. N/A remains valid without sensors.
Set UASM_LHM_PORT in the launching shell for a different local port.

## Disk0 and Disk1 assignments

Use Storage → choose Disk0 and Disk1 → Save Disk Assignments in Qt. The
preview sender reads these machine-local mount selections at startup. On
Windows, Save assignments & restart USB sender applies them to an already
running GUI-owned sender, or saves them for the next start.
Disk0 defaults to the system volume and Disk1 is unassigned until selected.
Unavailable selections remain saved, rather than falling back to another drive.
Old firmware represents missing/unassigned disk percentages as zero.
This does not change legacy Linux storage target IDs or the running v12.1 service.

## Release packaging backlog

Add a Windows launcher/shortcut with the UASM icon, eventually a packaged
executable or installer and separate background service/autostart support.
Keep Linux desktop launcher integration and service controls as separate tasks.

## Preview update and logging

The Control Center checks the tracked v13 branch, refuses dirty or diverged
checkouts, requests confirmation, then fast-forwards and relaunches. No resets,
service installation or dependency upgrades. If dependencies change, update
manually. The GUI-owned USB sender stops for the update; start it again after
relaunch. Application logs include startup, discovery, sender and updater events.
Windows diagnostics report whether the local LibreHardwareMonitor endpoint is
reachable. Process CPU percentages are normalized to total logical CPU capacity.

## Remaining v13 migration work

Native Arduino TFT preview, page profiles, firmware flashing, Wi-Fi
discovery/pairing/credential provisioning, qBittorrent controls, remote SSH
profiles and storage I/O graphs. Gaming and macro mode are intentionally excluded from v13. Keep the legacy Java windows
available until all those features and the pop-out tabs are migrated.

## Tests

~~~bash
python3 -m unittest discover -s tests -p 'test_qt_*.py'
QT_QPA_PLATFORM=offscreen ./.venv/bin/python3 -m uasm_qt --smoke
QT_QPA_PLATFORM=offscreen ./.venv/bin/python3 -m uasm_qt --dashboard-only --smoke
~~~

## Legacy Java feature parity checklist

Source: existing UniversalMonitorControlCenter.java and earlier UI walkthroughs.
Status is for the Qt preview, not a claim that all legacy features were complete.

| Legacy area | Porting target / remaining work |
| --- | --- |
| Dashboard | Linux service start/stop/restart/status/startup; debug mirror; live TFT preview; remote targets; install/update/uninstall |
| Flash | R3/Mega/R4 board selection, 2.8/3.5 inch variants, rotation, diff, custom sketch, cancellation, R4 Wi-Fi credentials |
| Arduino Profiles | Per-board page selection, profile create/update/import/export, sync headers and apply/flash |
| Monitor | USB and Wi-Fi policy, fixed endpoint/discovery, board and assigned host IDs, pairing reset, modules, qBittorrent (macro mode retired from v13 scope) |
| Storage I/O | Disk0/Disk1 preview assignments implemented; monitored mount selection, live read/write/utilization and Linux integration pending |
| Logs | Service logs and preview sender logs implemented; RayFetch/CLI actions, log filtering and shared diagnostics pending |
| Settings | Light/dark/black modes, efficiency, logging, debug controls, app management |
| Pop-out Main | CPU/RAM/GPU/VRAM/temps/history and processes implemented; richer per-thread and network views, service/stream controls pending |
| Pop-out Storage | Capacity, per-drive I/O graphs |
| Pop-out SSH Stats | Saved target integration, probe (legacy scaffold), eventual live remote telemetry |
| Pop-out Gaming Mode | Dropped from v13 scope by project owner |
| Pop-out Settings | Themes, refresh/efficiency, fullscreen, shared log and debug settings |

Design rule: concise control labels and live statuses; use Qt tooltips and small
focusable information controls for help, keeping essential warnings, errors,
confirmation prompts and actual operation outcomes visible. Do not port the old
plaintext sudo password storage. Keep platform privilege prompts and service
ownership explicit. Prioritize Wi-Fi telemetry and Windows sensor verification,
then Linux controls/shared sender, live Arduino preview, flashing and profiles.

## Windows Wi-Fi sender (first preview)

Stop USB sending first. Keep the R4 powered (use a separate USB power source
if needed), scan in Devices or Overview and choose the Wi-Fi target on Overview.
The assignment column matches all advertised host/hostname restrictions against
the local identity and route. Only boards assigned to this PC are eligible for
this preview; unassigned/other-host boards are not claimed. The sender checks
fresh UDP discovery before each connection, sends the existing UAM_PAIR
handshake, requires PAIR_OK, then sends the unchanged telemetry frames. Transient
network failures retry with a delay; pairing rejection stops. No firmware reset,
flashing or automatic selection of a different board. One target at a time;
legacy Linux services remain untouched. Windows connection preferences are not
yet an automatic transport policy. A successful TCP write does not confirm the
physical display rendered the packet. Manual click-triggered updates only.

## Native board management and Intel graphics (v13 preview)

Board management stages one selected official UNO R4 WiFi, UNO R3 or Mega
2560 sketch in a private temporary directory. R4 uses the existing 3.5-inch
DIYables firmware; R3/Mega support the existing 2.8/3.5-inch variants. Choose
Normal (1) or Flipped (3), compile only or compile and flash. To upload, connect
only the intended board, stop the legacy Linux service using the explicit authorized Stop button (or
systemctl manually), or stop the Windows GUI sender, and close other serial tools. Restart telemetry manually
after upload. Arduino CLI must already be installed; the prerequisites button
can install the selected core and libraries with explicit confirmation.
R4 Wi-Fi settings (SSID/password, unique board name, target IP/hostname, TCP
port) are optional and default to USB-only. Reassignment uses an explicit new
flashed target, not a pairing-reset command. Credentials are not saved by Qt;
they exist in the temporary build and compiled firmware until cleanup. Existing
custom local page headers are intentionally excluded: advanced profiles and
legacy flashing remain available through Java. No automatic port-switch retry,
no bulk upload, no background updates. Native flash has not been physically
verified yet. On Linux Intel graphics use sysfs if available, otherwise bounded
intel_gpu_top samples (busiest engine); unavailable/permission-blocked counters
are N/A, with no root escalation or global perf settings changes. Iris shared
RAM is not dedicated VRAM. Qt build version and Git revision are displayed
separately from legacy v12.1; firmware version is unchanged. Multi-target
Windows sender, full page profile editing, and remote page control remain open.

### R4 display compatibility and flash lifecycle

R4 board management supports RM68140 (existing default) and HX8357D, which
requires a compatible DIYables TFT Touch Shield library. Select the IC printed
on the new shield's packaging. A startup message is drawn before network setup,
and USB boot messages bracket TFT initialization. This does not change the
stable branch or existing default screen type. Qt compiles first, pauses an
active local Linux monitor immediately before upload, then restores it on
completion or failure. An inactive service is left inactive. System commands
use fixed sudo/systemctl paths and a fixed unit; sudo authorization first uses
noninteractive sudo, then an optional password retained only in process memory
until forgotten or the app exits. No plaintext credential file is used. Windows
sender still needs to be stopped explicitly. No hardware verification yet.

### Display compatibility and UI refinements

HX8357D now defaults to non-inverted output, with a manual inversion override.
R4 touch can be disabled; HX uses bounded raw pressure plus stable press and
release timing; RM retains its getTouch API with debouncing. Remember the last
successfully uploaded screen settings per board USB serial using local QSettings.
This is remembered selection, not automatic LCD hardware identification: the
vendor library exposes no supported read-ID API, and moving a shield to a new
board requires checking the selected driver. Successful upload does not prove
that the physical screen works. Linux starts the service after successful flash
if the explicit option is checked (default); a previously active service is
restored on failure too. Java and stable main remain unchanged. Qt adds persistent
light/dark themes, hover navigation, a default icon plus local image override,
and bounded, filterable application/flash/journal logs. No log-follow polling or
privilege escalation for journal reading. Hardware testing is still required.

### Linux service authorization

Default authorization tries noninteractive sudo first, then opens a real terminal
(Konsole, GNOME Terminal, Xfce Terminal or xterm) so sudo/PAM can prompt for
fingerprint or password. Desktop PolicyKit and the session-password approach
remain optional alternatives. Selection is local and persistent; passwords
are never stored by the interactive modes. Actual systemd state is checked
before advancing from pause to upload or reporting service restoration, since
terminal exit codes may not reflect the child result. No PAM/sudoers edits,
no privileged flashing, and no automatic retry after an interactive failure.

### HX8357D follow-up

Physical testing confirmed the new controller displays telemetry, stable touch
page switching and interactive Fedora fingerprint authorization. The panel
initially rendered black with inversion on but later switched to white around
the GPU page. The GPU layout has no independent color setting. For HX only,
deselect the LCD before resistive touch sampling, restore idle bus levels,
and reassert the selected inversion mode after touch reads and before/after
page drawing. Use the manufacturer's inversion-on default for new HX builds;
manual overrides still work. This is a targeted candidate fix, not yet a
hardware-confirmed root cause. RM68140 rendering and stable main are unchanged.

### Multi-target sender and kernel metadata

Explicitly check USB and assigned Wi-Fi targets on Overview. One sampler and
one packet generator feed independent connection workers. USB reconnects by
unique hardware serial/product ID; Wi-Fi verifies endpoint, name, assignment
and optional provisioned board identity on each connection. No implicit claim
or IP reassignment. New Qt R4 builds advertise the provisioned USB serial in
an optional discovery field; old boards lack this identity and require explicit
confirmation when selected with other boards. Do not select two transports
for the same physical Arduino. Linux preview sender is opt-in, refuses an
active installed service, and checks its state periodically; do not start the
legacy service or other serial senders concurrently. Legacy runtime remains
installed unchanged. Preview sender has not reached legacy Linux feature parity
(battery, qBittorrent, etc.). Firmware staging labels builds v13.0-dev without
changing VERSION or the checked-in generated headers. Separate KERNEL metadata
line preserves the 73-field payload; R4 CPU page displays it when sent by the
new preview Linux sender, not by existing stable services. Qt displays kernel
on Overview. Physical multi-board and firmware validation remain pending.

### Launchers and Intel permission diagnostics

Diagnostics can install a per-user Qt application menu shortcut on Linux or
Start menu shortcut on Windows. The command-line equivalent is
python -m uasm_qt.launcher from the preview checkout. Existing Java shortcuts
are untouched. Windows uses the preview interpreter (pythonw when available)
and does not install a service. On Linux the optional Intel repair uses an
interactive terminal and grants only CAP_PERFMON to the protected distro
intel_gpu_top binary after explicit approval; it refuses to overwrite any
existing capability state. The check reads the capability again after the
terminal closes. No global perf sysctl changes. Hardware and Windows launcher
installation still require testing.

### Sender parity pass

The CPU Threads page reserves a visible kernel row even with the legacy sender
and moves it up to y=278. For real kernel values, start the multi-target preview
sender after stopping the installed legacy service. Battery collection reuses
the original Linux sysfs/UPower logic, with psutil fallback on Windows. The
qBittorrent poller is read-only, opt-in through Connections, and uses the
preview checkout's existing local connection settings. Battery and qBittorrent
poll independently of telemetry and are shared across all boards. GPU clocks
are reported from Linux hardware counters or supported LHM sensors. Linux
shortcut test now accounts for platform-specific path escaping. Legacy storage
IO, debug mirror, full qBittorrent credential editor, remote SSH, native page
profiles and installed service migration are still pending; no stable checkout
or service changes are made by this commit.

Linux multi-target sending also acquires the legacy sender advisory lock and refuses to proceed if another process holds it or permissions prevent acquisition. No lock files are deleted or chmodded.

### Physical preview telemetry formatting feedback

Fedora distro name is restored using os-release, independent of kernel metadata;
uptime uses days/hours after 24 hours; CPU frequency uses GHz at >=1000 MHz,
otherwise actual MHz. Intel marketing names are extracted before 32-character
wire truncation. Linux storage displays physical disk model/capacity rows and
mounted-volume percentages separately, with a 10-second lsblk cache. Long
peripheral names reserve space for their real percentage suffix. G502 names
are compacted, and UPower native paths are normalized to reduce duplicates.
Missing hardware battery data is not fabricated. No firmware reflash required
for this sender-only update, and the 73-field encoder remains unchanged.

### Storage and peripheral display cleanup

Literal mount paths (including boot volumes when present) precede a separate Physical drives heading within the eight legacy rows. When space is limited, reserve up to two model rows and prioritize root/home and non-boot mounts. The preview packet adapter corrects the inherited interleaved extra-battery labels/states to the grouped order expected by R4 and Mega TFT parsers. Unknown peripheral states are omitted; known percentages remain visible, including phones. The legacy encoder and installed service are unchanged. No reflash required.

### Opt-in Linux v13 boot service

Overview provides Save service targets, Install v13 service, and Restore legacy
service. Migration uses a single named systemd drop-in on the existing
arduino-monitor.service, preserving its original unit and user. A local ignored
JSON file stores explicit board identities; old Wi-Fi boards without identity
must be reflashed first. The headless service has no Qt imports, uses the legacy
advisory lock, handles SIGTERM, and starts at boot. Rollback removes only the
migration override and restores the original enabled/active state. Existing
custom drop-ins, root services and mismatched users are refused. Stop the v13
service before applying checkout updates, then start it again. No automatic
software updates. This migration has not been physically tested; service state
alone does not confirm telemetry. Inspect journal logs and the display.

Fedora migration allows the exact distro-wide `/usr/lib/systemd/system/service.d/10-timeout-abort.conf` path without modifying it. All other existing drop-ins still require manual review. Regression tests cover the vendor path alone and alongside custom overrides.

The migration drop-in uses a literal absolute `WorkingDirectory` path (including spaces), not ExecStart-style quotes. `systemd-analyze verify` rejects the quoted form. A Linux syntax test exercises the generated service unit; migration failures now include service status and recent journal entries captured before rollback.
