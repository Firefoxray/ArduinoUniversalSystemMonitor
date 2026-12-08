"""Qt board manager with explicit compile/upload and local-only configuration."""
from __future__ import annotations

import sys
import socket
import shutil
from PySide6.QtCore import QProcess, QSettings, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QComboBox,
    QCheckBox, QLineEdit, QSpinBox, QPushButton, QPlainTextEdit, QMessageBox, QInputDialog,
)
from .backend import service_state
from .service_auth import terminal_command, service_command, service_reached
from .flash import (
    Board, Settings, FlashError, StagedFlash, boards, find_cli,
    validate_board, validate_settings, prerequisite_commands,
)


class FlashPanel(QWidget):
    busy_changed = Signal(bool)
    activity = Signal(str)

    def __init__(self, root, can_upload, parent=None):
        super().__init__(parent)
        self.root = root
        self.can_upload = can_upload
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read_output)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.failed)
        self.stage = None
        self.selected = None
        self.queue = []
        self.phase = ""
        self.secret = ""
        self.log_buffer = ""
        self.upload_after_compile = False
        self.busy = False
        self.restore_service = False
        self.operation_result = ""
        self.preferences = QSettings("RayCo", "UASM-Qt")
        self.flash_settings = None
        self.sudo_password = None  # Session memory only; never written to disk.
        layout = QVBoxLayout(self)
        heading = QLabel("Board management")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        info = QLabel("Configure and flash one USB board. Only the selected board is uploaded; a running local Linux monitor is paused and restored.")
        info.setWordWrap(True)
        layout.addWidget(info)
        self.form_widget = QWidget()
        form = QFormLayout(self.form_widget)
        self.board = QComboBox()
        self.board.currentIndexChanged.connect(self.board_changed)
        row = QHBoxLayout()
        row.addWidget(self.board, 1)
        refresh = QPushButton("Refresh boards")
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        form.addRow("USB board", row)
        self.screen = QComboBox()
        form.addRow("Screen", self.screen)
        self.rotation = QComboBox()
        self.rotation.addItem("Normal (1)", 1)
        self.rotation.addItem("Flipped (3)", 3)
        self.rotation.setToolTip("Changes the firmware's display rotation. Upload required.")
        form.addRow("Orientation", self.rotation)
        self.driver = QComboBox()
        self.driver.addItems(["RM68140", "HX8357D"])
        self.driver.setToolTip("Match the driver IC on the TFT packaging. A wrong driver can leave a white screen.")
        form.addRow("R4 TFT driver", self.driver)
        self.inversion = QComboBox()
        for label, value in (("Driver default (HX: inversion on)", -1), ("Normal colors", 0), ("Invert colors", 1)):
            self.inversion.addItem(label, value)
        self.inversion.setToolTip("Try the opposite setting if black appears white and colors are reversed.")
        form.addRow("R4 colors", self.inversion)
        self.touch = QCheckBox("Enable touchscreen page switching")
        self.touch.setChecked(True)
        self.touch.setToolTip("Disable touch on damaged or noisy resistive panels.")
        form.addRow(self.touch)
        self.start_after_flash = QCheckBox("Start monitor after successful flash")
        self.start_after_flash.setChecked(True)
        self.auth_mode = QComboBox()
        self.auth_mode.addItems(["Interactive sudo (fingerprint / password)", "Desktop authentication (PolicyKit)", "Session password"])
        saved_auth = self.preferences.value("service/auth_mode", self.auth_mode.itemText(0))
        if self.auth_mode.findText(saved_auth) >= 0:
            self.auth_mode.setCurrentText(saved_auth)
        self.auth_mode.currentTextChanged.connect(lambda value: self.preferences.setValue("service/auth_mode", value))
        self.auth_mode.setToolTip("Interactive sudo opens a terminal so PAM can request a fingerprint or password. No authentication policy is changed.")
        if sys.platform == "linux":
            form.addRow(self.start_after_flash)
            form.addRow("Service authorization", self.auth_mode)
        self.wifi = QCheckBox("Enable Wi-Fi in firmware")
        self.wifi.setToolTip("Unchecked: USB-only firmware. This does not clear EEPROM pairing.")
        form.addRow(self.wifi)
        self.wifi_fields = QWidget()
        wf = QFormLayout(self.wifi_fields)
        self.ssid = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.name = QLineEdit("R4_WIFI35")
        self.target_ip = QLineEdit()
        self.target_name = QLineEdit()
        self.target_name.setPlaceholderText(socket.gethostname())
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(5000)
        for label, field, tip in (
            ("SSID", self.ssid, "Network the Arduino itself joins."),
            ("Wi-Fi password", self.password, "Used only in the temporary build; not saved in the project."),
            ("Board name", self.name, "Unique identity advertised by Wi-Fi discovery."),
            ("Assigned PC IP", self.target_ip, "Computer that sends stats, not the Arduino IP."),
            ("Assigned hostname", self.target_name, "Exact host name; if both are set, both must match."),
            ("TCP port", self.port, "Port the Arduino listens on."),
        ):
            field.setToolTip(tip)
            wf.addRow(label, field)
        form.addRow(self.wifi_fields)
        self.wifi.toggled.connect(self.wifi_fields.setVisible)
        self.wifi_fields.hide()
        layout.addWidget(self.form_widget)
        controls = QHBoxLayout()
        self.setup = QPushButton("Install CLI prerequisites")
        self.setup.setToolTip("Install the selected board core and screen libraries using Arduino CLI. No upload.")
        self.setup.clicked.connect(self.install_prerequisites)
        self.compile = QPushButton("Compile only")
        self.compile.clicked.connect(lambda: self.begin(False))
        self.upload = QPushButton("Compile && flash")
        self.upload.setObjectName("primary")
        self.upload.clicked.connect(lambda: self.begin(True))
        for button in (self.setup, self.compile, self.upload):
            controls.addWidget(button)
        layout.addLayout(controls)
        if sys.platform == "linux":
            service_row = QHBoxLayout()
            for label, verb in (("Stop monitor service", "stop"), ("Start monitor service", "start")):
                button = QPushButton(label)
                button.setToolTip("Local systemd service; requires authorization. Does not install or change startup policy.")
                button.clicked.connect(lambda _checked=False, verb=verb: self.service_action(verb))
                service_row.addWidget(button)
            forget = QPushButton("Forget session authorization")
            forget.clicked.connect(self.forget_authorization)
            service_row.addWidget(forget)
            layout.addLayout(service_row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(1000)
        layout.addWidget(self.log, 1)
        self.refresh()

    def refresh(self):
        old = self.board.currentData()
        self.board.blockSignals(True)
        self.board.clear()
        for board in boards():
            self.board.addItem(f"{board.family} · {board.port} · {board.serial or 'no USB serial'}", board)
        if old:
            i = self.board.findData(old)
            if i >= 0:
                self.board.setCurrentIndex(i)
        self.board.blockSignals(False)
        self.board_changed()
        cli = find_cli()
        self.status.setText(f"Arduino CLI: {cli}" if cli else "Arduino CLI not found. Install it and reopen UASM.")
        self.set_buttons()

    def select_port(self, port):
        self.refresh()
        for i in range(self.board.count()):
            if self.board.itemData(i).port == port:
                self.board.setCurrentIndex(i)
                return True
        return False

    def board_changed(self, *_):
        board = self.board.currentData()
        r4 = bool(board and board.family == "UNO R4 WiFi")
        old = self.screen.currentText()
        self.screen.clear()
        self.screen.addItems(["3.5"] if r4 else ["2.8", "3.5"])
        self.screen.setCurrentText(old if old in ["2.8", "3.5"] and not r4 else "3.5")
        self.driver.setEnabled(r4)
        self.inversion.setEnabled(r4)
        self.touch.setEnabled(r4)
        self.driver.setCurrentIndex(0)
        self.inversion.setCurrentIndex(0)
        self.touch.setChecked(True)
        self.rotation.setCurrentIndex(0)
        if board and board.serial:
            key = self.board_key(board)
            saved_driver = self.preferences.value(key + "/driver", "RM68140")
            if r4 and saved_driver in ("RM68140", "HX8357D"):
                self.driver.setCurrentText(saved_driver)
                self.inversion.setCurrentIndex(max(0, self.inversion.findData(self.preferences.value(key + "/inversion", -1, type=int))))
                self.touch.setChecked(self.preferences.value(key + "/touch", True, type=bool))
            self.rotation.setCurrentIndex(max(0, self.rotation.findData(self.preferences.value(key + "/rotation", 1, type=int))))
            if not r4 and self.preferences.value(key + "/screen", "3.5") in ("2.8", "3.5"):
                self.screen.setCurrentText(self.preferences.value(key + "/screen", "3.5"))
        self.wifi.setEnabled(r4)
        if not r4:
            self.wifi.setChecked(False)
        self.set_buttons()

    @staticmethod
    def board_key(board):
        return f"boards/{board.family}/{board.serial.encode('utf-8').hex()}"

    def remember_flash(self):
        if self.selected and self.selected.serial and self.flash_settings:
            key = self.board_key(self.selected)
            for name in ("driver", "inversion", "touch", "rotation", "screen"):
                self.preferences.setValue(key + "/" + name, getattr(self.flash_settings, name))
            self.preferences.sync()

    def set_buttons(self):
        enabled = bool(self.board.currentData()) and not self.busy and bool(find_cli())
        for button in (self.setup, self.compile, self.upload):
            button.setEnabled(enabled)
        self.form_widget.setEnabled(not self.busy)

    def settings(self):
        board = self.board.currentData()
        if not isinstance(board, Board):
            raise FlashError("Select a supported Arduino.")
        return Settings(board.family, self.screen.currentText(), self.rotation.currentData(),
                        self.wifi.isChecked(), self.ssid.text(), self.password.text(),
                        self.name.text().strip(), self.target_ip.text().strip(),
                        self.target_name.text().strip(), self.port.value(), self.driver.currentText(),
                        self.inversion.currentData(), self.touch.isChecked())

    def require_upload_ready(self, check_service=True):
        validate_board(self.selected)
        reason = self.can_upload()
        if reason:
            raise FlashError(reason)
        if check_service and sys.platform == "linux":
            active, _ = service_state()
            if active not in ("inactive", "failed"):
                raise FlashError("Stop the local monitor first: sudo systemctl stop arduino-monitor.service\nThen retry flashing. Start the service manually after flashing.")
        if not self.selected.serial and not self.selected.location:
            raise FlashError("USB board identity unavailable; cannot safely select it.")

    def begin(self, upload):
        if self.busy:
            return
        reason = self.can_upload()
        if reason:
            self.status.setText(reason)
            return
        try:
            settings = self.settings()
            validate_settings(settings)
            self.selected = self.board.currentData()
            if upload:
                self.require_upload_ready(check_service=False)
                wifi = f"Wi-Fi: {settings.board_name} → {settings.target_ip or settings.target_name}" if settings.wifi else "USB-only"
                answer = QMessageBox.question(
                    self, "Confirm firmware upload",
                    f"Replace firmware on {self.selected.family} ({self.selected.port})?\n"
                    f"Screen: {settings.screen} inches · Rotation: {settings.rotation} · Driver: {settings.driver}\n{wifi}\n\n"
                    "A running Linux monitor service will be paused before upload and restored afterward.\n"
                    "This uses default firmware pages. Existing custom page settings will not be carried over.")
                if answer != QMessageBox.StandardButton.Yes:
                    return
            self.secret = settings.password if settings.wifi else ""
            self.flash_settings = settings
            self.stage = StagedFlash(self.root, settings, self.selected.serial)
            self.upload_after_compile = upload
            self.log.clear()
            self.set_busy(True)
            self.run("compile", self.stage.compile_args())
        except (FlashError, OSError) as exc:
            self.status.setText(str(exc))
            self.finish_session()

    def install_prerequisites(self):
        if self.busy:
            return
        reason = self.can_upload()
        if reason:
            self.status.setText(reason)
            return
        try:
            settings = self.settings()
            self.queue = prerequisite_commands(settings.family, settings.screen)
        except (FlashError, KeyError) as exc:
            self.status.setText(str(exc))
            return
        if QMessageBox.question(self, "Install Arduino dependencies",
                                "Download the selected Arduino core and libraries? This does not flash any board.") != QMessageBox.StandardButton.Yes:
            self.queue.clear()
            return
        self.log.clear()
        self.set_busy(True)
        self.run("setup", self.queue.pop(0))

    def forget_authorization(self):
        self.sudo_password = None
        self.status.setText("Session authorization forgotten.")

    def service_action(self, verb):
        if self.busy or sys.platform != "linux" or verb not in ("start", "stop"):
            return
        reason = self.can_upload()
        if reason:
            self.status.setText(reason)
            return
        if QMessageBox.question(self, "Local monitor service",
                                f"{verb.capitalize()} arduino-monitor.service on this computer?") != QMessageBox.StandardButton.Yes:
            return
        self.set_busy(True)
        self.start_service_command(verb, "service")

    def start_service_command(self, verb, phase):
        self.phase = phase
        self.status.setText(f"Requesting service {verb}…")
        self.log.appendPlainText(f"> systemctl {verb} arduino-monitor.service")
        self.activity.emit(f"Service · {verb} requested ({phase})")
        # Use only fixed system executables and a fixed unit. Try cached sudo /
        # scoped sudoers policy first; if unavailable, use a session-only secret.
        sudo = "/usr/bin/sudo"
        systemctl = "/usr/bin/systemctl"
        import os
        if not os.path.isfile(sudo) or not os.path.isfile(systemctl):
            self.status.setText("sudo/systemctl unavailable. Manage the monitor manually.")
            self.finish_session()
            return
        self.service_verb = verb
        self.service_auth_attempted = False
        self.service_auth_interactive = False
        self.process.start(sudo, ["-n", *service_command(verb)])

    def retry_service_auth(self):
        if self.service_auth_attempted:
            if self.auth_mode.currentIndex() == 2:
                self.sudo_password = None
            return False
        self.service_auth_attempted = True
        mode = self.auth_mode.currentIndex()
        if mode == 0:
            command = terminal_command(self.service_verb)
            if not command:
                self.log.appendPlainText("No supported terminal found. Select desktop authentication or manage the service manually.")
                return False
            program, arguments = command
            self.service_auth_interactive = True
            self.status.setText("Authorize in the terminal: scan your fingerprint or enter your password.")
            self.activity.emit("Service · waiting for interactive sudo authorization")
            self.process.start(program, arguments)
            return True
        if mode == 1:
            pkexec = shutil.which("pkexec")
            if not pkexec:
                self.log.appendPlainText("PolicyKit executable not found. Choose interactive sudo.")
                return False
            self.status.setText("Authorize the service action in the desktop authentication dialog.")
            self.process.start(pkexec, service_command(self.service_verb))
            return True
        if self.sudo_password is None:
            password, ok = QInputDialog.getText(
                self, "Authorize local service",
                "sudo password (remember in this application session only):",
                QLineEdit.EchoMode.Password,
            )
            if not ok:
                return False
            self.sudo_password = password
        self.process.start("/usr/bin/sudo", ["-S", "-p", "", *service_command(self.service_verb)])
        # QProcess buffers writes until the child starts. Never log or persist it.
        self.process.write((self.sudo_password + "\n").encode("utf-8"))
        self.process.closeWriteChannel()
        return True

    def prepare_upload(self):
        try:
            self.require_upload_ready(check_service=False)
            if sys.platform == "linux":
                active, _ = service_state()
                if active == "active":
                    self.start_service_command("stop", "pause")
                    return
                if active not in ("inactive", "failed"):
                    raise FlashError(f"Monitor service state is {active}; upload blocked.")
            self.upload_now()
        except FlashError as exc:
            self.status.setText(f"Compiled successfully; upload blocked: {exc}")
            self.finish_session()

    def upload_now(self):
        try:
            self.require_upload_ready()
            self.run("upload", self.stage.upload_args(self.selected.port))
        except FlashError as exc:
            self.status.setText(f"Upload blocked: {exc}")
            self.complete_operation()

    def complete_operation(self):
        if self.restore_service:
            self.operation_result = self.status.text()
            self.restore_service = False
            self.start_service_command("start", "restore")
        else:
            self.finish_session()

    def set_busy(self, busy):
        self.busy = busy
        self.set_buttons()
        self.busy_changed.emit(busy)

    def run(self, phase, args):
        cli = find_cli()
        if not cli:
            self.status.setText("Arduino CLI not found.")
            self.complete_operation()
            return
        self.phase = phase
        self.status.setText({"compile": "Compiling…", "upload": "Uploading firmware — do not unplug", "setup": "Installing prerequisites…"}[phase])
        self.log.appendPlainText(f"> arduino-cli {args[0]} ({phase})")
        self.activity.emit(f"Flash · starting {phase}")
        self.process.start(cli, args)

    def read_output(self, flush=False):
        self.log_buffer += bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        lines = self.log_buffer.split("\n")
        self.log_buffer = lines.pop()
        if flush and self.log_buffer:
            lines.append(self.log_buffer)
            self.log_buffer = ""
        for line in lines:
            # Do not print Wi-Fi header values when compiler diagnostics echo a line.
            if "WIFI_PASS_VALUE" in line or "WIFI_SSID_VALUE" in line:
                line = "[Wi-Fi credential line omitted]"
            elif self.secret:
                line = line.replace(self.secret, "[password]")
            clean = line.rstrip("\r")
            self.log.appendPlainText(clean)
            self.activity.emit(f"Flash · {self.phase}: {clean}")

    def finished(self, code, exit_status):
        self.read_output(True)
        if not self.busy:
            return
        service_phase = self.phase in ("service", "pause", "restore")
        # Some terminal emulators do not propagate the child exit code. Verify
        # the real systemd state before claiming a service operation succeeded.
        active = service_state()[0] if service_phase else ""
        reached = service_reached(self.service_verb, active) if service_phase else False
        failed = (not reached) if service_phase else (code != 0 or exit_status != QProcess.ExitStatus.NormalExit)
        if service_phase:
            self.log.appendPlainText(f"Monitor state: {active} (authorization command exit {code})")
        if failed:
            if service_phase and self.retry_service_auth():
                return
            if self.phase == "restore":
                self.status.setText(self.operation_result + "\nMonitor restart failed; start it manually.")
                self.finish_session()
                return
            self.status.setText(f"{self.phase.capitalize()} failed ({code}). " + (f"Monitor state: {active}. " if service_phase else "") + "Review output.")
            # If a stop actually succeeded despite an error, do not leave it stopped.
            if self.phase == "pause" and service_state()[0] == "inactive":
                self.restore_service = True
            self.complete_operation()
            return
        if self.phase == "pause":
            self.restore_service = True
            self.upload_now()
        elif self.phase == "restore":
            self.status.setText(self.operation_result + "\nMonitor service restored.")
            self.finish_session()
        elif self.phase == "setup" and self.queue:
            self.run("setup", self.queue.pop(0))
        elif self.phase == "compile" and self.upload_after_compile:
            self.prepare_upload()
        else:
            if self.phase == "upload":
                self.remember_flash()
                if sys.platform == "linux" and self.start_after_flash.isChecked():
                    self.restore_service = True
            self.status.setText({"compile": "Compilation succeeded; no firmware uploaded.",
                                 "upload": "Upload succeeded. Check the physical display.",
                                 "setup": "Arduino prerequisites installed.",
                                 "service": "Service action completed."}[self.phase])
            self.complete_operation()

    def failed(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            if self.phase == "restore":
                self.status.setText(self.operation_result + "\nCould not restart the monitor; start it manually.")
            else:
                self.status.setText(f"Command could not start: {self.process.errorString()}")
            self.complete_operation()

    def finish_session(self):
        self.activity.emit(self.status.text())
        self.flash_settings = None
        if self.stage:
            self.stage.close()
            self.stage = None
        self.queue.clear()
        self.restore_service = False
        self.operation_result = ""
        self.secret = ""
        self.log_buffer = ""
        self.password.clear()
        self.set_busy(False)
