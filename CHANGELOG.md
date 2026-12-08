## Unreleased
- v13 development: multi-target USB/Wi-Fi preview sender with per-board connection status, serial identity and independent retries; v13 firmware staging labels, R4 kernel metadata, per-user shortcuts, and optional Intel performance-counter permissions diagnostics.
- v13 development: native per-board Qt compile/upload, orientation and R4 Wi-Fi assignment configuration, Intel DRM/optional intel_gpu_top telemetry, and clearer Qt build identification. Legacy Java retained; stable runtime and firmware version unchanged.

## v12.1 - 2026-09-15
- Promoted Arduino Universal System Monitor from the 12.0.x Beta line to stable `v12.1` across the shared `VERSION` source, README, Python/Java version consumers, and all generated Arduino firmware version headers.
- Added Fedora 45 as the current tested Fedora desktop target and installed Fedora-native `python3-psutil` and `python3-pyserial` dependencies so the systemd monitor service survives Python changes across Fedora upgrades.
- Added Fedora runtime dependency verification and documented recovery for `ModuleNotFoundError` failures after a Fedora major-version upgrade.
- Fixed Fedora Arduino CLI setup by using the shared official Arduino installer/bootstrap path instead of relying on an unavailable Fedora DNF package.
- Restored the project screenshot gallery to the GitHub README and synchronized R4, R3 2.8/3.5, and Mega 2.8/3.5 firmware display version text to `v12.1`.

## v12.0.1 Beta - 2026-04-26
- Updated the Java Control Center launcher/runtime detection to prefer Java 25 from PATH, JAVA_HOME, and common `/usr/lib/jvm` locations (including Fedora 44 defaults), while keeping Java 21 as an optional fallback.
- Replaced the outdated Java requirement messaging with Fedora 44-friendly guidance that recommends `sudo dnf install java-25-openjdk java-25-openjdk-devel` when JDK tooling is missing.
- Updated FakeArduinoDisplay Gradle Java toolchain/compatibility to Java 25 and refreshed Fedora setup/docs to install Java 25 JDK packages by default.

## v12.0 Beta - 2026-04-18
- Bumped shared project version references to `v12.0 Beta` and synchronized generated Arduino version headers.
- Updated README install guidance so Fedora and Debian are presented side-by-side, with Linux Mint guidance aligned to the Debian path.
- Documented and automated user PATH launcher setup so `uasm` commands can be used directly without `python3 ...` or `./` prefixes after install/update.
- Updated install/update scripts to refresh CLI launcher symlinks in `~/.local/bin` (`uasm`, `uasm-fetch`, `uasmfetch`, `rayfetch`, `uasm-update`).

## v11.8 Beta - 2026-04-18
- Kept one unified Python runtime model and expanded CLI ergonomics without introducing a split service-vs-desktop architecture.
- Added first-class CLI subcommands to `UniversalArduinoMonitor.py` (`fetch`, `status`, `update`, `doctor`, `config`) while preserving legacy flags and long-running sender behavior.
- Added compatibility launchers for CLI usage (`uasm`, `rayfetch`, `uasm-update`) so one-shot and update workflows map to the same backend.
- Formalized UASM naming as primary CLI by adding `uasm-fetch` and `uasmfetch` fetch aliases while keeping `rayfetch` as an optional personality alias.
- Refactored CLI command wiring around a small command registry so extending commands later is straightforward without duplicating parser logic.
- Expanded `uasm doctor` checks to include service/systemd status, serial visibility, network basics, transport settings, and optional tool availability.
- Reduced runtime overhead by caching storage target discovery, throttling storage I/O recomputation, caching host IP lookups, and caching `lspci` GPU line parsing.
- Fixed a battery/upower command compatibility bug by restoring a `run_command` compatibility alias.
- Improved Debian guidance and package coverage in docs/install paths while preserving Fedora workflows.
- Bumped shared version references to `v11.8 Beta` and synchronized generated Arduino version headers.

## v11.7 Beta - 2026-04-13
- Unified Control Center + Desktop Monitor quick settings around one shared runtime settings model (single in-app source of truth for debug/log filters/efficiency sync between windows).
- Converted the Control Center Settings tab into the primary settings page and moved the working monitor connection/settings panel there.
- Reduced Desktop Monitor Settings to quick controls only (theme, efficiency quick toggle, shared debug status/toggle) and removed inert scaffold-only toggles.
- Added shared debug ON/OFF controls in both Control Center Settings and desktop popup controls, wired to real `debug_enabled` config updates and synced status indicators.
- Fixed log filtering by category so app logs, warnings/errors, and command/service logs are emitted only when their matching toggle is enabled.
- Bumped displayed/defined version text to `v11.7 Beta` (VERSION, README, generated Arduino headers, and Java Control Center labels).

## v11.6 - 2026-04-09
- Bumped the shared project version to v11.6 across VERSION, README, generated Arduino app headers, and Control Center/dashboard version references.
- Replaced packet-driven immediate UI redraws with a centralized UI scheduler (250 ms tick) that applies staggered refresh cadences (labels 1000 ms, meters 500 ms, charts 1000 ms) so rendering is capped and predictable.
- Added aggressive visibility gating so hidden tabs/pages and minimized/hidden pop-out windows no longer keep repainting high-cost dashboard/storage surfaces in the background.
- Refactored dashboard rendering into a snapshot-consumer model: packet ingestion now stores the latest snapshot, and UI painting consumes cached state only on scheduler ticks.
- Updated dashboard/storage rendering to diff-based updates so unchanged values skip repaint work; history/chart buffers now advance only on chart cadence instead of every packet.
- Added lightweight performance instrumentation/timing with periodic offender summaries for stat collection, control-center update, pop-out update, chart update, storage page update, and log rendering.
- Reduced expensive paint effects in efficiency mode by default (lower antialias cost, simplified gradient usage, reduced unnecessary repaint triggers) to cut Xwayland/GPU load.
- Optimized log rendering to append only new lines during normal operation and rebuild only when old lines roll off, avoiding full log-pane re-render on every message.

## v11.5 Beta - 2026-04-08
- Bumped the shared project version to v11.5 Beta across VERSION, README, generated Arduino app headers, runtime/version labels, and Control Center/dashboard/pop-out visible version text.
- Removed obsolete dashboard controls (Open Storage I/O Tab guidance/button and Update from Latest Codex Branch debug button) and reflowed the service/debug sections for a cleaner dashboard layout.
- Reworked Control Center Storage I/O layout so Home Disk selectors and storage action buttons are vertically stacked with no overlap while keeping the drive activity area wide.
- Fixed refresh/theme regressions for storage target checkboxes and related controls so light/dark switching remains reversible without white-on-white artifacts.
- Added scrollable Storage I/O graph containers in both Control Center and pop-out Storage tabs, and expanded storage activity rendering to scale with all detected targets instead of feeling capped to three visible rows.

# Changelog

## v11.4 - 2026-04-08
- Bumped the shared project version to v11.4 across VERSION, README, generated Arduino app headers, runtime/version labels, and Control Center/dashboard-visible version text.
- Reworked the Storage page layout in the Java fake display preview so Storage I/O is now a first-class, highly visible "Storage I/O (Drive Activity)" panel separated from capacity/mount details.
- Increased Storage I/O visual prominence with larger per-drive cards, clearer Read/Write/Util labels, larger graphs, and explicit drive target labeling (`Drive 1/2/3`) so activity is obvious at a glance.
- Added always-visible no-data and stream-status messaging so the Storage I/O section remains present even before live SIO packets arrive, including a waiting/debug line and a clear "No storage I/O activity yet" fallback.

## v11.3 - 2026-04-08
- Bumped the shared project version to v11.3 across VERSION, README, generated Arduino app headers, runtime/version labels, and dashboard-visible version text.
- Improved desktop dashboard GPU responsiveness with a short recent-sample smoothing buffer and lightweight weighted averaging so brief zero spikes no longer dominate visible GPU usage.
- Kept Arduino monitor refresh cadence unchanged; desktop pop-out rendering now uses its own UI repaint timer so dashboard responsiveness is decoupled from Arduino transport send interval.
- Added standalone dashboard groundwork by introducing a dashboard-only launch mode (`--dashboard-only`) and dedicated launch scripts so the pop-out workflow can run without displaying the full Control Center window.

## v11.2 - 2026-04-08
- Bumped the shared project version to v11.2 across VERSION, generated Arduino app headers, dashboard version labels, and README references.
- Removed the **Close Pop-Out** button from the Arduino preview panel and kept the panel layout clean with the remaining dashboard-launch action.
- Updated **Open Pop Out Desktop Dashboard** so opening the pop-out now also ensures the dashboard stream is started automatically (with guards to avoid duplicate starts when already active).
- Increased the visual separation between the final Statistics bar and the **Top Processes** section in the pop-out dashboard for clearer section boundaries.
- Unified pop-out bar styling so Statistics, Network, Storage, and CPU Thread Activity bars all use the same severity-based green→amber→red intensity color behavior.

## v11.1 Beta - 2026-04-07
- Bumped the shared project version to v11.1 Beta across VERSION and generated Arduino app headers.
- Added RayFetch one-shot CLI modes to `UniversalArduinoMonitor.py` without changing the default long-running sender behavior (`--rayfetch`, `--json`, `--payload-preview`, `--arduino-status`).
- Added a shared snapshot path in the Python monitor (`collect_snapshot`) so sender and one-shot CLI outputs reuse the same Fedora/Linux monitor data source.
- Upgraded the desktop pop-out **Gaming Mode** tab from placeholder cards to a structured telemetry framework layout (game/app, FPS, frametime, GPU/CPU, RAM/VRAM, session/source state).
- Added Fedora/Linux MangoHud-oriented telemetry scaffolding in the Control Center so Gaming Mode now has a real backend path for future live FPS/frametime ingestion and later Arduino gaming-page reuse.
- Added a pop-out dashboard RayFetch CLI launcher box (alias-to-flag mapping + editable ASCII logo defaults) that runs one-shot monitor commands asynchronously and streams output into dashboard logs.
- Updated pop-out dashboard version visibility so the window title and summary cards clearly show the active project version.

## v11.0 - 2026-04-07
- Restored the 11.0 changelog milestone entry so the documented 11.x release chain is preserved alongside 11.1 and 11.2.

## v10.5 Beta - 2026-04-06
- Bumped the shared project version to v10.5 Beta across VERSION and generated Arduino app headers.
- Fixed Control Center update detection so it compares local/remote branch divergence and reports already-up-to-date states instead of always running update flow.
- Moved preview pop-out controls + preview network stats to the top of the preview panel so they are reachable without scrolling and prioritized ahead of the embedded monitor view.
- Expanded preview network labeling to show interface-aware LAN/VPN IPv4 lines (when available) instead of a single unqualified PC IP field.
- Renamed visible Control Center and desktop pop-out dashboard titles to Ray Co. branding.
- Added a new pop-out **Update & Restart** control and preserved existing service/log controls.
- Added a third theme option (Black mode) while keeping Light mode and the existing dark-blue mode, with synchronized behavior in the main window and pop-out dashboard.
- Fixed Settings / Profiles help text readability for dark themes by forcing theme-aware text coloring for HTML help blocks (including **Profiles Quick Guide**).
- Added a new multi-tab pop-out framework with **Main Desktop Monitor**, **SSH Stats**, **Gaming Mode**, and **Desktop Monitor Settings** pages; the SSH tab now includes a reusable remote-target scaffold and SSH probe starter workflow for future remote stat streaming.

## v10.4 Beta - 2026-04-06
- Bumped the shared project version to v10.4 Beta across VERSION and generated Arduino app headers.
- Fixed desktop pop-out GPU temperature gauge scaling so Fahrenheit-formatted values no longer pin to 100%.
- Moved the System Summary Wi-Fi/IP/Version row upward to avoid clipping/overlap in the pop-out dashboard card.

## v10.3 Beta - 2026-04-06
- Bumped the shared project version to v10.3 Beta and updated all VERSION-driven display surfaces to render as `Version: v10.3 Beta`.
- Fixed first-open desktop pop-out theming so dark/light mode now applies immediately (including child controls/indicators) without requiring a manual toggle refresh.
- Added an in-popout Light mode toggle and explicit dashboard-stream controls so the pop-out can start/stop fake ports + preview wiring directly.
- Prevented pop-out close actions from cascading into the main control center close path, and kept fullscreen close handling isolated to the pop-out window only.
- Improved pop-out readability with clearer button labels, corrected startup Service/Debug indicator colors, denser top-process rows, and a smaller footer log split.
- Improved dashboard rendering readability: fixed System Summary text overlap, clarified graph legend spacing/contrast, and thickened history lines for default-size viewing.
- Corrected GPU temperature formatting to display as temperature units instead of percent-like output where inappropriate.
- Refined storage labels/rows to prioritize meaningful entries (root/srv/other mounts) and suppress duplicate low-value disk lines.

## v10.2 Beta - 2026-04-06
- Bumped the shared project version to v10.2 Beta across VERSION and generated Arduino app headers.
- Improved desktop pop-out dashboard reliability in dark mode so log/status text remains readable after resize/re-layout.
- Added download/upload history overlays to the Live History graph in desktop overview mode.
- Expanded Network / Storage telemetry rendering to show additional detected storage mount lines when available.
- Filled the previous empty side-panel space under pop-out controls with compact runtime summary cards.

## v10.1 Beta - 2026-04-05
- Release documentation retained for the 10.x chain before v10.2/v10.3 so the post-10.0 progression remains complete in this changelog.

## v10.0 Beta - 2026-04-04
- Baseline 10.x Beta release entry retained to preserve continuity for every documented update since 10.0.

## v9.9 - 2026-03-28
- Bumped the shared project version to v9.9 across VERSION, generated Arduino app headers, and docs.
- Added configurable storage selection + disk0/disk1 mapping controls and wiring across monitor/control-center flows.
- Added qBittorrent readability + seeding telemetry improvements and optional network down/up graph series toggles before flashing.


## v9.7.1 - 2026-03-27
- Bumped the shared project version to v9.7.1 so VERSION-driven Python/Java/Arduino version displays stay aligned.
- Changed Wi-Fi connection priority so a configured fixed `wifi_host` is attempted first over direct TCP, with UDP discovery treated as optional fallback/debug behavior.
- Updated monitor startup/runtime logging to explicitly call out direct host/IP attempts versus discovery fallback attempts.
- Improved UDP discovery robustness by broadcasting to interface-derived directed broadcast addresses in addition to `255.255.255.255`.
- Updated Control Center Wi-Fi wording/modes to make fixed host/IP the recommended default workflow and discovery the secondary fallback path.
- Kept discovery troubleshooting tooling available (including debug toggles and network scan) while improving scan broadcast coverage on multi-interface Linux hosts.

## v9.7 - 2026-03-24
- Bumped the shared project version to v9.7 so VERSION-driven Python/Java/Arduino version displays stay aligned.
- Made the Control Center Update button use a positive green theme style and renamed the default flash action to "Flash Arduino's".
- Added independent UNO R3 and Mega screen-size selectors for flashing so Mega no longer inherits UNO mode by default.
- Fixed profile page toggle behavior by adding a Home-page disable confirmation prompt and preventing profile-toggle checkbox theme regressions that turned controls white while switching/pressing.
- Corrected the R4 profile-page label mapping from "Storage" to "Extra Statistics" while preserving the existing firmware page macro IDs.
- Moved board profile persistence to a machine-local config path with legacy migration support, and added Control Center import/export actions for manual backup/restore to any filesystem location.
- Ensured imported/saved board profile settings are immediately re-applied/synced to generated page_config.local.h headers so explicit profile choices remain the source of truth.

## v9.6.0 - 2026-03-23
- Updated Control Center profile persistence/import-export behavior so board profile changes are easier to keep consistent per machine.
- Fixed board page naming/styling mismatches in the Control Center profile flow.
- Separated UNO R3 vs Mega screen-size flashing selectors so board families no longer share one size choice.
- Tightened profile-to-page application behavior so selected profile choices apply more predictably.

## v9.5.3 - 2026-03-23
- Bumped the shared project version to v9.5.3 so the repo VERSION file, generated Arduino headers, Python monitor startup banner, Control Center title/header, and flashing output stay aligned.
- Simplified the Mega and UNO R3 2.8-inch touch flow to full-screen tap-to-advance paging with clean looping and no footer navigation buttons.
- Split the Mega / R3 combined GPU + Network screen into separate GPU and Network pages and enlarged the key values for readability.
- Split the 2.8-inch combined Storage + Power details into dedicated Storage and Power pages with less cramped layouts.
- Added hostname and uptime as footer text on the UNO R4 WiFi Usage Graph page without intruding on the graph area.

## v9.5.2 - 2026-03-22
- Added update pre-check logic so the Control Center only runs the full update flow when the remote branch is newer, and now shows a clear already-up-to-date message otherwise.
- Added centralized generated app version headers for the Arduino Mega 3.5, UNO R3 2.8, and UNO R3 3.5 sketches, and rendered the version in each display header so the program header stays on v9.5.2.
- Cleaned up the Flash tab Wi-Fi header area by removing the redundant top-middle Wi-Fi label/status badge while keeping the Mode WIFI indicator and moving R4 Wi-Fi credential controls closer to it.
- Restored horizontal scrolling on the Dashboard and Flash tab scroll containers while keeping the more compact layout changes.
- Changed the Control Center default launch size to 1340 x 940.
- Restored the long-form documented changelog presence in the repo docs and refreshed the lead README preview image to use screenshots/quad1.JPEG.

## v9.5.1 - 2026-03-22
- Refactored runtime version loading to read from the top-level VERSION file so the Python monitor, Java Control Center, and Arduino builds all share one version source.
- Kept generated Arduino app-version headers in sync with repo versioning during the build/update flow.

## v9.5.0 - 2026-03-22
- Centralized versioning and refreshed the dashboard flow.
- Aligned the newer storage, battery, and display UI updates with the v9.5 release line.

## v9.4 - 2026-03-22
- Added simultaneous USB + Wi-Fi monitor output.
- Unified Wi-Fi TCP port persistence across the monitor config, Control Center, and flashed Arduino settings.
- Added automatic Arduino dependency installation before R4 WiFi reflashing.
- Fixed display-rotation persistence, flash-path handling, and broader README/documentation cleanup.

## v9.3 - 2026-03-21
- Added Wi-Fi pairing handshake and persistence support for Arduino UNO R4 WiFi boards.
- Added pairing reset flows and the no-reflash EEPROM reset path.

## v9.2 - 2026-03-21
- Refined branding, Control Center version display, and flash preview/logging.

## v9.1 - 2026-03-21
- Updated icons and branding using the Arduino preview art already in the project.

## v9.0 - 2026-03-21
- Added layered default/shared/local config support.
- Refreshed project branding for the 9.x release line.

## v8.13 - 2026-03-21
- Removed duplicate nested R4 Wi-Fi monitor/sketch copies and consolidated to one canonical workflow.

## v8.12 - 2026-03-20
- Added UNO R3 mode selection, visible display toggles in the action area, and monitor connection port settings.

## v8.11 - 2026-03-20
- Switched real credentials to git-ignored local Wi-Fi config files.

## v8.10 - 2026-03-20
- Added warnings around committing real Wi-Fi credentials and cleaned up .gitignore behavior.

## v8.9 - 2026-03-20
- Added committed Wi-Fi config templates and the GUI save-to-header flow before flashing.

## v8.8 - 2026-03-20
- Improved USB priority behavior, cleaned up the R4 layout, and reduced duplicate USB + Wi-Fi updates.

## v8.7 - 2026-03-20
- Made R4 WiFi the default Linux monitor/config path with USB-only and Wi-Fi mode controls.

## v8.6 - 2026-03-19
- Cleaned up project and Control Center version metadata and refreshed the README.

## v8.5 - 2026-03-19
- Cleaned up the Control Center layout/theme, custom-sketch status, improved labels, and Mega touchscreen behavior.

## v8.4 - 2026-03-19
- Added Control Center update rebuild/relaunch behavior and the visible in-app version display.

## v7.0
- Historical changelog placeholder retained so the documented release chain still includes the pre-8.x project era.

## v6.0
- Historical changelog placeholder retained so the older release trail is not dropped from the docs again.

## v5.0
- Historical changelog placeholder retained to keep the version continuity visible from the older releases you documented.

## v4.0
- Historical changelog placeholder retained so the README and changelog once again preserve the longer-running release chain.

## v3.0
- Historical changelog placeholder retained to preserve the older project history that existed before the recent docs rewrite.

## v2.0
- Historical changelog placeholder retained so the documented version trail continues after the initial release.

## v1.0
- Initial release.
