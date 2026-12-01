"""Qt board manager with explicit compile/upload and local-only configuration."""
from __future__ import annotations

import sys
import socket
import shutil
from PySide6.QtCore import QProcess, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QComboBox,
    QCheckBox, QLineEdit, QSpinBox, QPushButton, QPlainTextEdit, QMessageBox,
)
from .backend import service_state
from .flash import (
    Board, Settings, FlashError, StagedFlash, boards, find_cli,
    validate_board, validate_settings, prerequisite_commands,
)


class FlashPanel(QWidget):
    busy_changed = Signal(bool)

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
        layout = QVBoxLayout(self)
        heading = QLabel("Board management")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        info = QLabel("Configure and flash one USB board. Other boards and the installed service are not modified.")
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
        self.upload = QPushButton("Compile & flash")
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
        self.wifi.setEnabled(r4)
        if not r4:
            self.wifi.setChecked(False)
        self.set_buttons()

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
                        self.target_name.text().strip(), self.port.value())

    def require_upload_ready(self):
        validate_board(self.selected)
        reason = self.can_upload()
        if reason:
            raise FlashError(reason)
        if sys.platform == "linux":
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
                self.require_upload_ready()
                wifi = f"Wi-Fi: {settings.board_name} → {settings.target_ip or settings.target_name}" if settings.wifi else "USB-only"
                answer = QMessageBox.question(
                    self, "Confirm firmware upload",
                    f"Replace firmware on {self.selected.family} ({self.selected.port})?\n"
                    f"Screen: {settings.screen} inches · Rotation: {settings.rotation}\n{wifi}\n\n"
                    "This uses default firmware pages. Existing custom page settings will not be carried over.")
                if answer != QMessageBox.StandardButton.Yes:
                    return
            self.secret = settings.password if settings.wifi else ""
            self.stage = StagedFlash(self.root, settings)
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

    def service_action(self, verb):
        if self.busy or sys.platform != "linux" or verb not in ("start", "stop"):
            return
        reason = self.can_upload()
        if reason:
            self.status.setText(reason)
            return
        pkexec = shutil.which("pkexec")
        systemctl = shutil.which("systemctl")
        if not pkexec or not systemctl:
            self.status.setText(f"Run manually: sudo systemctl {verb} arduino-monitor.service")
            return
        if QMessageBox.question(self, "Local monitor service",
                                f"{verb.capitalize()} arduino-monitor.service on this computer?") != QMessageBox.StandardButton.Yes:
            return
        self.phase = "service"
        self.set_busy(True)
        self.status.setText(f"Requesting service {verb}…")
        self.log.appendPlainText(f"> systemctl {verb} arduino-monitor.service")
        self.process.start(pkexec, [systemctl, verb, "arduino-monitor.service"])

    def set_busy(self, busy):
        self.busy = busy
        self.set_buttons()
        self.busy_changed.emit(busy)

    def run(self, phase, args):
        cli = find_cli()
        if not cli:
            self.status.setText("Arduino CLI not found.")
            self.finish_session()
            return
        self.phase = phase
        self.status.setText({"compile": "Compiling…", "upload": "Uploading firmware — do not unplug", "setup": "Installing prerequisites…"}[phase])
        self.log.appendPlainText(f"> arduino-cli {args[0]} ({phase})")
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
            self.log.appendPlainText(line.rstrip("\r"))

    def finished(self, code, exit_status):
        self.read_output(True)
        if not self.busy:
            return
        if code != 0 or exit_status != QProcess.ExitStatus.NormalExit:
            self.status.setText(f"{self.phase.capitalize()} failed ({code}). Review output. No automatic retry or port switching.")
            self.finish_session()
            return
        if self.phase == "setup" and self.queue:
            self.run("setup", self.queue.pop(0))
        elif self.phase == "compile" and self.upload_after_compile:
            try:
                self.require_upload_ready()
                self.run("upload", self.stage.upload_args(self.selected.port))
            except FlashError as exc:
                self.status.setText(f"Compiled successfully; upload blocked: {exc}")
                self.finish_session()
        else:
            self.status.setText({"compile": "Compilation succeeded; no firmware uploaded.",
                                 "upload": "Upload succeeded. Check the physical display and restart telemetry.",
                                 "setup": "Arduino prerequisites installed.",
                                 "service": "Service action completed."}[self.phase])
            self.finish_session()

    def failed(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.status.setText(f"Command could not start: {self.process.errorString()}")
            self.finish_session()

    def finish_session(self):
        if self.stage:
            self.stage.close()
            self.stage = None
        self.queue.clear()
        self.secret = ""
        self.log_buffer = ""
        self.password.clear()
        self.set_busy(False)
