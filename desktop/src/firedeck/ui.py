"""Native Qt desktop MVP. All device work runs outside the UI thread."""

from __future__ import annotations

import shutil
import sys
from collections import deque
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .adb import Adb, Device
from .config import Config
from .device_ops import app_detail, app_settings, extract_apks, force_stop, uninstall_user_app
from .feature_ui import FeaturePages
from .metrics import Monitor, Sample
from .telemetry import TelemetryStore

BG = "#111317"
PANEL = "#1b1e23"
PANEL2 = "#242830"
TEXT = "#eef0f3"
MUTED = "#9aa3af"
ORANGE = "#ff843a"
BORDER = "#343941"
STYLE = f"""
QWidget {{background:{BG}; color:{TEXT}; font-family: "Noto Sans", "Inter", sans-serif; font-size:13px;}}
QLabel {{background:transparent;}}
QFrame#panel {{background:{PANEL}; border:1px solid {BORDER}; border-radius:12px;}}
QLabel#muted {{color:{MUTED};}}
QLabel#title {{font-size:27px; font-weight:700;}}
QLabel#metric {{font-size:26px; font-weight:700; color:{TEXT};}}
QLabel#accent {{color:{ORANGE}; font-weight:700;}}
QPushButton {{background:{PANEL2}; border:1px solid {BORDER}; border-radius:8px; padding:9px 14px; font-weight:600;}}
QPushButton:hover {{border-color:{ORANGE}; background:#30343b;}}
QPushButton:pressed {{background:#513625;}}
QPushButton#primary {{background:{ORANGE}; border-color:{ORANGE}; color:#171717;}}
QPushButton#primary:hover {{background:#ffa269;}}
QPushButton:disabled {{color:#68707b; background:#202329; border-color:#2d3138;}}
QLineEdit,QComboBox {{background:{PANEL2}; border:1px solid {BORDER}; border-radius:8px; padding:9px; selection-background-color:{ORANGE};}}
QLineEdit:focus,QComboBox:focus {{border-color:{ORANGE};}}
QListWidget {{background:transparent; border:0; outline:0;}}
QListWidget::item {{padding:11px 14px; border-radius:8px; margin:2px 5px;}}
QListWidget::item:selected {{background:#3b3029; color:{ORANGE};}}
QListWidget::item:hover {{background:#292d34;}}
QScrollArea {{border:0;}}
"""


class JobSignals(QObject):
    done = Signal(object)
    error = Signal(str)


class Job(QRunnable):
    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.signals = JobSignals()

    def run(self):
        try:
            self.signals.done.emit(self.fn())
        except Exception as e:
            self.signals.error.emit(str(e))


class Sparkline(QWidget):
    def __init__(self, color=ORANGE):
        super().__init__()
        self.values = deque(maxlen=60)
        self.color = QColor(color)
        self.setMinimumHeight(90)

    def add(self, value):
        if value is not None:
            self.values.append(value)
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(PANEL))
        p.setPen(QPen(QColor(BORDER), 1))
        for y in (0.25, 0.5, 0.75):
            p.drawLine(0, int(self.height() * y), self.width(), int(self.height() * y))
        if len(self.values) > 1:
            p.setPen(QPen(self.color, 2.5))
            hi = max(100, max(self.values))
            vals = list(self.values)
            for i in range(1, len(vals)):
                x1 = (i - 1) * self.width() / (len(vals) - 1)
                x2 = i * self.width() / (len(vals) - 1)
                y1 = self.height() * (1 - vals[i - 1] / hi)
                y2 = self.height() * (1 - vals[i] / hi)
                p.drawLine(int(x1), int(y1), int(x2), int(y2))


class MetricCard(QFrame):
    def __init__(self, title, subtitle=""):
        super().__init__()
        self.setObjectName("panel")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 15, 18, 15)
        lay.setSpacing(5)
        label = QLabel(title.upper())
        label.setObjectName("muted")
        label.setStyleSheet("font-size:11px;font-weight:700;letter-spacing:1px;")
        self.value = QLabel("Unavailable")
        self.value.setObjectName("metric")
        self.sub = QLabel(subtitle)
        self.sub.setObjectName("muted")
        self.sub.setWordWrap(True)
        lay.addWidget(label)
        lay.addWidget(self.value)
        lay.addWidget(self.sub)


class Window(FeaturePages, QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FireDeck — Fire TV Manager")
        self.resize(1180, 760)
        self.setMinimumSize(900, 600)
        self.config = Config()
        self.pool = QThreadPool.globalInstance()
        self.jobs = set()
        self.serial = None
        self.monitor = None
        self.busy = False
        self.scanning = False
        self.retry_delay = 2
        self.mirror = None
        self.connected = False
        self.inventory = {}
        self.telemetry = TelemetryStore(
            retention_days=int(self.config.data.get("retention_days", 30))
        )
        self.current_sample = None
        self.recording_path = None
        self._build()
        self.refresh_devices()
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.refresh_metrics)
        self.poll.start(max(2, int(self.config.data.get("poll_seconds", 4))) * 1000)
        self.health = QTimer(self)
        self.health.timeout.connect(self.refresh_devices)
        self.health.start(12000)

    def work(self, fn, done=None, error=None):
        job = Job(fn)
        if done:
            job.signals.done.connect(done)
        job.signals.error.connect(error or self.show_error)
        job.signals.done.connect(lambda result: self.jobs.discard(job))
        job.signals.error.connect(lambda message: self.jobs.discard(job))
        self.jobs.add(job)
        self.pool.start(job)

    def show_error(self, message):
        self.status.showMessage(message, 8000)

    def panel(self, layout=None):
        f = QFrame()
        f.setObjectName("panel")
        if layout:
            f.setLayout(layout)
        return f

    def page(self, title, subtitle):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)
        t = QLabel(title)
        t.setObjectName("title")
        layout.addWidget(t)
        s = QLabel(subtitle)
        s.setObjectName("muted")
        s.setWordWrap(True)
        layout.addWidget(s)
        return w, layout

    def _build(self):
        self.setStyleSheet(STYLE)
        root = QWidget()
        self.setCentralWidget(root)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        sidebar = QFrame()
        sidebar.setFixedWidth(204)
        sidebar.setStyleSheet(f"QFrame{{background:#17191e;border-right:1px solid {BORDER};}}")
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(13, 18, 13, 18)
        side.setSpacing(10)
        brand = QLabel("◆  FireDeck")
        brand.setStyleSheet(f"font-size:21px;font-weight:800;color:{ORANGE};padding:4px 11px;")
        side.addWidget(brand)
        tagline = QLabel("FIRE TV CONTROL CENTER")
        tagline.setStyleSheet(
            f"color:{MUTED};font-size:9px;letter-spacing:1.1px;padding-left:13px;"
        )
        side.addWidget(tagline)
        side.addSpacing(20)
        self.nav = QListWidget()
        side.addWidget(self.nav, 1)
        self.names = [
            "Overview",
            "Devices",
            "Remote",
            "Applications",
            "APK Installer",
            "Files",
            "Screen Mirror",
            "Processes",
            "Performance",
            "Logs",
            "Diagnostics",
        ]
        for name in self.names:
            self.nav.addItem(name)
        side.addWidget(QLabel("LATER PHASES  ·  PLANNED"))
        later = QLabel("Automation · Terminal\nSettings · TV app · OS research")
        later.setObjectName("muted")
        later.setStyleSheet(f"color:{MUTED};font-size:10px;padding:4px;")
        side.addWidget(later)
        shell.addWidget(sidebar)
        main = QWidget()
        body = QVBoxLayout(main)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        header = QFrame()
        header.setFixedHeight(56)
        header.setStyleSheet(f"QFrame{{background:{BG};border-bottom:1px solid {BORDER};}}")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(30, 0, 30, 0)
        self.crumb = QLabel("Overview")
        self.crumb.setStyleSheet("font-weight:700;")
        hl.addWidget(self.crumb)
        hl.addStretch()
        self.connection = QLabel("●  Checking devices")
        self.connection.setObjectName("muted")
        hl.addWidget(self.connection)
        body.addWidget(header)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self._overview()
        self._devices()
        self._remote()
        self._apps()
        self._apk()
        self._files()
        self._mirror()
        self._processes()
        self._performance()
        self._logs()
        self._diagnostics()
        self.nav.currentRowChanged.connect(self.change_page)
        self.nav.setCurrentRow(0)
        shell.addWidget(main, 1)
        self.status = self.statusBar()
        self.status.showMessage("Ready")

    def change_page(self, index):
        if index >= 0:
            self.stack.setCurrentIndex(index)
            self.crumb.setText(self.names[index])
            if index == 3 and self.connected:
                self.refresh_apps()
            if index == 5 and self.connected:
                self.refresh_remote()
            if index == 7 and self.connected:
                self.refresh_processes()
            if index == 8:
                self.refresh_history()
            if index == 10 and self.connected and not self.diagnostic_data:
                self.refresh_diagnostics()

    def _overview(self):
        w, layout = self.page(
            "Device overview",
            "Live readings from the selected Fire TV. Unavailable values are shown explicitly.",
        )
        self.device_summary = QLabel("Discovering connected devices…")
        self.device_summary.setObjectName("accent")
        layout.addWidget(self.device_summary)
        grid = QGridLayout()
        grid.setSpacing(12)
        self.cards = {}
        for i, (key, title, sub) in enumerate(
            [
                ("cpu", "CPU usage", "Total, sampled"),
                ("ram", "Available RAM", "Reclaimable memory accounted for"),
                ("swap", "Swap used", "Compressed swap where configured"),
                ("storage", "Storage available", "/data partition"),
                ("temp", "Temperature", "Sensor, if accessible"),
                ("uptime", "Uptime", "Since last reboot"),
            ]
        ):
            c = MetricCard(title, sub)
            self.cards[key] = c
            grid.addWidget(c, i // 3, i % 3)
        layout.addLayout(grid)
        chartpanel = self.panel()
        cl = QVBoxLayout(chartpanel)
        cl.setContentsMargins(18, 16, 18, 16)
        h = QLabel("CPU HISTORY  ·  LAST 60 SAMPLES")
        h.setObjectName("muted")
        cl.addWidget(h)
        self.chart = Sparkline()
        cl.addWidget(self.chart)
        layout.addWidget(chartpanel)
        layout.addStretch()
        self.stack.addWidget(w)

    def _devices(self):
        w, layout = self.page(
            "Devices", "Discover ADB connections and save a name for the device you select."
        )
        line = QHBoxLayout()
        self.device_list = QComboBox()
        line.addWidget(self.device_list, 1)
        scan = QPushButton("Refresh")
        scan.clicked.connect(self.refresh_devices)
        line.addWidget(scan)
        choose = QPushButton("Select device")
        choose.setObjectName("primary")
        choose.clicked.connect(self.select_device)
        line.addWidget(choose)
        layout.addLayout(line)
        q = self.panel()
        ql = QVBoxLayout(q)
        ql.setContentsMargins(20, 18, 20, 18)
        ql.setSpacing(13)
        ql.addWidget(QLabel("CONNECT OVER LOCAL NETWORK"))
        row = QHBoxLayout()
        self.host = QLineEdit()
        self.host.setPlaceholderText("Fire TV IP or host name")
        row.addWidget(self.host, 1)
        self.port = QLineEdit("5555")
        self.port.setFixedWidth(84)
        row.addWidget(self.port)
        connect = QPushButton("Connect")
        connect.clicked.connect(self.connect_host)
        row.addWidget(connect)
        ql.addLayout(row)
        self.nickname = QLineEdit()
        self.nickname.setPlaceholderText("Optional device name")
        ql.addWidget(self.nickname)
        hint = QLabel(
            "ADB authorization must be accepted on the TV. Connections use your existing ADB key."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        ql.addWidget(hint)
        layout.addWidget(q)
        self.device_details = QLabel("Select a connected device to see its information.")
        self.device_details.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.device_details.setObjectName("muted")
        self.device_details.setWordWrap(True)
        layout.addWidget(self.device_details)
        layout.addStretch()
        self.stack.addWidget(w)

    def _remote(self):
        w, layout = self.page(
            "Remote",
            "Keyboard: arrows move, Enter selects, Escape goes back, Space pauses or plays.",
        )
        outer = QHBoxLayout()
        outer.addStretch()
        f = self.panel()
        f.setFixedWidth(350)
        fl = QVBoxLayout(f)
        fl.setContentsMargins(24, 24, 24, 24)
        fl.setSpacing(10)

        def row(buttons):
            r = QHBoxLayout()
            r.setSpacing(8)
            for title, code in buttons:
                b = QPushButton(title)
                b.setMinimumHeight(47)
                b.clicked.connect(lambda checked=False, c=code: self.send_key(c))
                r.addWidget(b)
            fl.addLayout(r)

        row([("⌂  Home", 3), ("↶  Back", 4), ("☰  Menu", 82)])
        row([("", ""), ("▲", 19), ("", "")])
        row([("◀", 21), ("●  OK", 23), ("▶", 22)])
        row([("", ""), ("▼", 20), ("", "")])
        row([("⏮", 88), ("⏯", 85), ("⏭", 87)])
        for b in f.findChildren(QPushButton):
            if not b.text():
                b.setVisible(False)
        outer.addWidget(f)
        outer.addStretch()
        layout.addLayout(outer)
        layout.addStretch()
        self.stack.addWidget(w)
        mapping = {
            Qt.Key_Up: 19,
            Qt.Key_Down: 20,
            Qt.Key_Left: 21,
            Qt.Key_Right: 22,
            Qt.Key_Return: 23,
            Qt.Key_Enter: 23,
            Qt.Key_Escape: 4,
            Qt.Key_Space: 85,
        }
        for key, code in mapping.items():
            shortcut = QShortcut(QKeySequence(key), w)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(lambda c=code: self.send_key(c))

    def _apps(self):
        w, layout = self.page(
            "Applications",
            "User and system packages. Select an app for available details and safe actions.",
        )
        toolbar = QHBoxLayout()
        refresh = QPushButton("Refresh apps")
        refresh.clicked.connect(self.refresh_apps)
        toolbar.addWidget(refresh)
        launch = QPushButton("Launch selected")
        launch.setObjectName("primary")
        launch.clicked.connect(self.launch_app)
        toolbar.addWidget(launch)
        toolbar.addStretch()
        layout.addLayout(toolbar)
        self.app_list = QListWidget()
        layout.addWidget(self.app_list, 1)
        self.app_list.currentItemChanged.connect(lambda current, previous: self.show_app_detail())
        self.app_details = QPlainTextEdit()
        self.app_details.setReadOnly(True)
        self.app_details.setMaximumHeight(140)
        layout.addWidget(self.app_details)
        actions = QHBoxLayout()
        for title, handler in [
            ("Force stop", self.force_stop_app),
            ("Restart", self.restart_app),
            ("App settings", self.open_app_settings),
            ("Extract APK", self.extract_app_apks),
            ("Favourite", self.toggle_favourite),
            ("Uninstall", self.uninstall_app),
        ]:
            b = QPushButton(title)
            b.clicked.connect(handler)
            actions.addWidget(b)
        layout.addLayout(actions)
        self.app_count = QLabel("No application inventory yet")
        self.app_count.setObjectName("muted")
        layout.addWidget(self.app_count)
        self.stack.addWidget(w)

    def _mirror(self):
        w, layout = self.page(
            "Screen mirror",
            "scrcpy opens a separate native window. Audio capture is disabled for this Android 9 device.",
        )
        preset = QHBoxLayout()
        preset.addWidget(QLabel("Quality preset"))
        self.preset = QComboBox()
        self.preset.addItems(
            [
                "Low resource · 720p / 20 fps",
                "Balanced · 1080p / 30 fps",
                "High quality · 1080p / 60 fps",
            ]
        )
        preset.addWidget(self.preset, 1)
        layout.addLayout(preset)
        line = QHBoxLayout()
        start = QPushButton("Start mirroring")
        start.setObjectName("primary")
        start.clicked.connect(self.start_mirror)
        line.addWidget(start)
        stop = QPushButton("Stop mirroring")
        stop.clicked.connect(self.stop_mirror)
        line.addWidget(stop)
        line.addStretch()
        layout.addLayout(line)
        self.mirror_status = QLabel("Not running")
        self.mirror_status.setObjectName("muted")
        layout.addWidget(self.mirror_status)
        self.record_status = QLabel("Recording: off")
        self.record_status.setObjectName("muted")
        layout.addWidget(self.record_status)
        self.record_timer = QTimer(self)
        self.record_timer.timeout.connect(self.update_record_status)
        captures = self.panel()
        cl = QVBoxLayout(captures)
        cl.addWidget(QLabel("CAPTURES"))
        row = QHBoxLayout()
        row.addWidget(QPushButton("Screenshot", clicked=self.capture_screenshot))
        row.addWidget(QPushButton("Start recording", clicked=self.start_recording))
        row.addWidget(QPushButton("Stop recording", clicked=self.stop_recording))
        row.addWidget(QPushButton("Capture folder", clicked=self.choose_capture_folder))
        cl.addLayout(row)
        self.capture_preview = QLabel("No capture in this session")
        self.capture_preview.setObjectName("muted")
        self.capture_preview.setAlignment(Qt.AlignCenter)
        self.capture_preview.setMinimumHeight(180)
        cl.addWidget(self.capture_preview)
        self.capture_list = QListWidget()
        self.capture_list.setMaximumHeight(110)
        self.capture_list.itemDoubleClicked.connect(
            lambda item: QDesktopServices.openUrl(QUrl.fromLocalFile(item.data(Qt.UserRole)))
        )
        cl.addWidget(self.capture_list)
        layout.addWidget(captures)
        layout.addStretch()
        self.stack.addWidget(w)

    def capture_folder(self):
        return Path(
            self.config.data.get("capture_dir", str(Path.home() / "Pictures" / "FireDeck"))
        ).expanduser()

    def choose_capture_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select capture folder", str(self.capture_folder())
        )
        if folder:
            self.config.data["capture_dir"] = folder
            self.config.save()

    def capture_screenshot(self):
        if not self.connected:
            return self.show_error("Select an online device")
        path = self.capture_folder() / (
            "firedeck-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".png"
        )
        serial = self.serial

        def done(saved):
            if serial != self.serial:
                return
            pix = QPixmap(str(saved))
            self.capture_preview.setPixmap(
                pix.scaled(360, 190, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
            item = QListWidgetItem(saved.name)
            item.setData(Qt.UserRole, str(saved))
            self.capture_list.insertItem(0, item)
            self.status.showMessage(f"Screenshot saved to {saved}", 6000)

        self.work(lambda: Adb(serial).screenshot(path), done)

    def start_recording(self):
        from PySide6.QtCore import QProcess

        if not self.connected:
            return self.show_error("Select an online device")
        if self.mirror and self.mirror.state() != QProcess.ProcessState.NotRunning:
            return self.show_error("Stop the current mirror first")
        default = self.capture_folder() / (
            "firedeck-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".mp4"
        )
        path, _ = QFileDialog.getSaveFileName(
            self, "Save screen recording", str(default), "MP4 video (*.mp4)"
        )
        if not path:
            return
        self.recording_path = Path(path)
        self.record_started_at = None
        self.start_mirror()

    def stop_recording(self):
        if not self.recording_path:
            return self.show_error("No recording is active")
        self.stop_mirror()
        self.record_timer.stop()
        if self.recording_path.exists():
            self.status.showMessage(f"Recording saved to {self.recording_path}", 6000)
            item = QListWidgetItem(self.recording_path.name)
            item.setData(Qt.UserRole, str(self.recording_path))
            self.capture_list.insertItem(0, item)
        else:
            self.show_error("Recording file was not created")
        self.recording_path = None
        self.record_status.setText("Recording: off")

    def update_record_status(self):
        if self.recording_path and self.record_started_at:
            elapsed = int((datetime.now() - self.record_started_at).total_seconds())
            self.record_status.setText(f"Recording: {elapsed // 60:02d}:{elapsed % 60:02d}")

    def _mirror_started(self):
        self.mirror_status.setText("Mirroring active")
        if self.recording_path:
            self.record_started_at = datetime.now()
            self.record_timer.start(1000)
            self.update_record_status()

    def _mirror_finished(self, code):
        self.record_timer.stop()
        self.mirror_status.setText(f"Stopped · exit {code}")

    def refresh_devices(self):
        if self.scanning:
            return
        self.scanning = True

        def done(devices):
            self.scanning = False
            old = self.serial
            self.device_list.clear()
            for d in devices:
                label = (
                    self.config.data["profiles"].get(d.serial, {}).get("name", d.model or d.serial)
                )
                self.device_list.addItem(f"{label}  ·  {d.state}  ·  {d.serial}", d)
            desired = old or self.config.data.get("selected")
            if desired:
                for i in range(self.device_list.count()):
                    if self.device_list.itemData(i).serial == desired:
                        self.device_list.setCurrentIndex(i)
                        break
            active = next((d for d in devices if d.serial == desired), None)
            if active and active.state == "device":
                if not self.connected or self.serial != active.serial:
                    self.activate(active)
                self.retry_delay = 2
            elif self.serial:
                self.connected = False
                self.connection.setText("●  Device offline")
                self.device_summary.setText("Device offline — reconnecting")
                self.health.start(min(self.retry_delay, 60) * 1000)
                self.retry_delay = min(self.retry_delay * 2, 60)
                if ":" in self.serial and self.serial.count(":") == 1:
                    host, port = self.serial.rsplit(":", 1)
                    if port.isdigit():
                        self.work(
                            lambda: Adb().connect(host, int(port)), lambda _: None, lambda e: None
                        )
            elif devices:
                live = next((d for d in devices if d.state == "device"), None)
                if live:
                    self.activate(live)
                else:
                    self.connection.setText("●  Authorization needed")
            else:
                self.connection.setText("●  No device connected")

        self.work(
            lambda: Adb().devices(),
            done,
            lambda e: (setattr(self, "scanning", False), self.status.showMessage(e, 8000)),
        )

    def activate(self, device: Device):
        if self.serial and self.serial != device.serial:
            self.cancel_apk_install()
            self.stop_logs()
            self.stop_mirror()
            self.recording_path = None
        self.serial = device.serial
        self.connected = True
        self.monitor = Monitor(Adb(self.serial))
        self.config.remember(
            self.serial,
            self.nickname.text().strip()
            or self.config.data["profiles"]
            .get(self.serial, {})
            .get("name", device.model or self.serial),
        )
        self.connection.setText(f"●  Connected · {device.model or device.serial}")
        self.connection.setStyleSheet("color:#79d8a1;font-weight:700;")
        self.device_summary.setText(f"{device.model or device.serial}  ·  Live ADB connection")
        self.health.start(12000)
        self.refresh_inventory()
        self.refresh_metrics()

    def select_device(self):
        d = self.device_list.currentData()
        if not d:
            return self.show_error("No device selected")
        if d.state != "device":
            return self.show_error(f"Device is {d.state}")
        self.activate(d)

    def connect_host(self):
        host = self.host.text().strip()
        try:
            port = int(self.port.text())
        except ValueError:
            return self.show_error("Port must be a number")
        self.connection.setText("●  Connecting…")
        self.work(
            lambda: Adb().connect(host, port),
            lambda result: (self.status.showMessage(result, 5000), self.refresh_devices()),
        )

    def refresh_inventory(self):
        serial = self.serial
        self.work(lambda: Adb(serial).inventory(), lambda data: self._inventory_done(serial, data))

    def _inventory_done(self, serial, data):
        if serial != self.serial:
            return
        self.inventory = data
        self.device_details.setText(
            "\n".join(f"{k.replace('_', ' ').title()}: {v}" for k, v in data.items())
        )

    def refresh_metrics(self):
        if not self.connected or self.busy or not self.monitor:
            return
        self.busy = True
        monitor = self.monitor
        self.work(
            monitor.sample,
            lambda result: self._sample_done(monitor, result),
            lambda e: self._sample_error(e),
        )

    def _sample_error(self, e):
        self.busy = False
        self.show_error(e)

    def _sample_done(self, monitor: Monitor, s: Sample):
        self.busy = False
        if monitor is not self.monitor:
            return
        self.current_sample = s
        serial = self.serial
        self.work(
            lambda: self.telemetry.add(serial, s),
            lambda _: None,
            lambda e: self.status.showMessage("Telemetry storage: " + e, 5000),
        )

        def mib(v):
            return f"{v / 1024:.0f} MiB" if v is not None else "Unavailable"

        self.cards["cpu"].value.setText(
            f"{s.cpu_percent:.0f}%" if s.cpu_percent is not None else "Sampling…"
        )
        self.cards["ram"].value.setText(mib(s.mem_available_kib))
        self.cards["ram"].sub.setText(f"of {mib(s.mem_total_kib)} physical RAM")
        self.cards["swap"].value.setText(
            mib(s.swap_total_kib - s.swap_free_kib)
            if s.swap_total_kib is not None and s.swap_free_kib is not None
            else "Unavailable"
        )
        self.cards["storage"].value.setText(mib(s.data_available_kib))
        self.cards["storage"].sub.setText(f"of {mib(s.data_total_kib)} on /data")
        self.cards["temp"].value.setText(
            f"{s.temperature_c:.1f} °C" if s.temperature_c is not None else "Unavailable"
        )
        self.cards["uptime"].value.setText(
            f"{s.uptime_seconds / 3600:.1f} h" if s.uptime_seconds is not None else "Unavailable"
        )
        self.chart.add(s.cpu_percent)

    def send_key(self, code: int):
        if not self.connected:
            return self.show_error("Select an online device first")
        self.work(
            lambda: Adb(self.serial).key(code),
            lambda _: self.status.showMessage("Remote command sent", 2000),
        )

    def refresh_apps(self):
        if not self.connected:
            return self.show_error("Select an online device first")
        self.app_count.setText("Loading applications…")
        serial = self.serial
        self.work(lambda: Adb(serial).all_apps(), lambda apps: self._apps_done(serial, apps))

    def _apps_done(self, serial, apps):
        if serial != self.serial:
            return
        self.app_list.clear()
        favourites = set(self.config.data.get("favorites", []))
        for package in apps:
            item = QListWidgetItem(("★  " if package in favourites else "") + package)
            item.setData(Qt.UserRole, package)
            self.app_list.addItem(item)
        self.app_count.setText(f"{len(apps)} packages")

    def selected_package(self):
        item = self.app_list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def show_app_detail(self):
        package = self.selected_package()
        if not package or not self.connected:
            return
        serial = self.serial
        self.app_details.setPlainText("Loading package details…")

        def done(d):
            if serial != self.serial or package != self.selected_package():
                return
            self.app_details.setPlainText(
                f"Package: {d.package}\nVersion: {d.version_name or 'Unavailable'} ({d.version_code or 'Unavailable'})\nClass: {'System' if d.system else 'User installed'} · Running: {'Yes' if d.running else 'No'} · Launcher: {'Yes' if d.launcher else 'No'}\nInstall paths: {', '.join(d.paths) or 'Unavailable'}\nApp label, icon and size: Unavailable through current ADB query"
            )

        self.work(lambda: app_detail(Adb(serial), package), done)

    def launch_app(self):
        package = self.selected_package()
        if not package:
            return self.show_error("Select an application first")
        serial = self.serial
        self.work(
            lambda: Adb(serial).launch(package),
            lambda _: self.status.showMessage(f"Launched {package}", 4000),
        )

    def force_stop_app(self):
        package = self.selected_package()
        if not package:
            return self.show_error("Select an application first")
        if (
            QMessageBox.question(self, "Force stop", f"Force stop {package}?")
            != QMessageBox.StandardButton.Yes
        ):
            return
        serial = self.serial
        self.work(lambda: force_stop(Adb(serial), package), lambda _: self.show_app_detail())

    def restart_app(self):
        package = self.selected_package()
        if not package:
            return self.show_error("Select an application first")
        if (
            QMessageBox.question(self, "Restart app", f"Restart {package}?")
            != QMessageBox.StandardButton.Yes
        ):
            return
        serial = self.serial

        def action():
            force_stop(Adb(serial), package)
            return Adb(serial).launch(package)

        self.work(action, lambda _: self.status.showMessage(f"Restarted {package}", 5000))

    def open_app_settings(self):
        package = self.selected_package()
        if not package:
            return self.show_error("Select an application first")
        serial = self.serial
        self.work(
            lambda: app_settings(Adb(serial), package),
            lambda _: self.status.showMessage("Opened app settings", 4000),
        )

    def extract_app_apks(self):
        package = self.selected_package()
        if not package:
            return self.show_error("Select an application first")
        folder = QFileDialog.getExistingDirectory(self, "Extract APKs to", str(Path.home()))
        if not folder:
            return
        serial = self.serial
        self.work(
            lambda: extract_apks(Adb(serial), package, Path(folder)),
            lambda files: self.status.showMessage(f"Extracted {len(files)} APK file(s)", 6000),
        )

    def toggle_favourite(self):
        package = self.selected_package()
        if not package:
            return self.show_error("Select an application first")
        favourites = set(self.config.data.get("favorites", []))
        if package in favourites:
            favourites.remove(package)
        else:
            favourites.add(package)
        self.config.data["favorites"] = sorted(favourites)
        self.config.save()
        item = self.app_list.currentItem()
        item.setText(("★  " if package in favourites else "") + package)

    def uninstall_app(self):
        package = self.selected_package()
        if not package:
            return self.show_error("Select an application first")
        if (
            QMessageBox.question(
                self,
                "Uninstall user app",
                f"Uninstall {package}? Its app data may be removed. System apps are protected.",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        serial = self.serial
        self.work(
            lambda: uninstall_user_app(Adb(serial), package),
            lambda result: (self.status.showMessage(result, 6000), self.refresh_apps()),
        )

    def start_mirror(self):
        if not self.connected:
            return self.show_error("Select an online device first")
        if not shutil.which("scrcpy"):
            return self.show_error("scrcpy is not installed")
        from PySide6.QtCore import QProcess

        if self.mirror and self.mirror.state() != QProcess.ProcessState.NotRunning:
            return
        self.mirror = QProcess(self)
        self.mirror.started.connect(self._mirror_started)
        self.mirror.finished.connect(lambda code, status: self._mirror_finished(code))
        self.mirror.errorOccurred.connect(
            lambda error: self.mirror_status.setText(self.mirror.errorString())
        )
        size, fps, bitrate = [(1280, 20, "2M"), (1920, 30, "4M"), (1920, 60, "8M")][
            self.preset.currentIndex()
        ]
        args = [
            "--serial",
            self.serial,
            "--max-size",
            str(size),
            "--max-fps",
            str(fps),
            "--video-bit-rate",
            bitrate,
            "--no-audio",
        ]
        if self.recording_path:
            args += ["--record", str(self.recording_path)]
        self.mirror.start("scrcpy", args)
        self.mirror_status.setText("Starting scrcpy…")

    def stop_mirror(self):
        from PySide6.QtCore import QProcess

        if self.mirror and self.mirror.state() != QProcess.ProcessState.NotRunning:
            self.mirror.terminate()
            self.mirror.waitForFinished(2000)
            if self.mirror.state() != QProcess.ProcessState.NotRunning:
                self.mirror.kill()
                self.mirror.waitForFinished(2000)
        self.record_timer.stop()
        self.mirror_status.setText("Not running")

    def closeEvent(self, event):
        self.cancel_apk_install()
        self.stop_logs()
        self.stop_mirror()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("FireDeck")
    icon = Path(__file__).resolve().parent / "resources" / "icon-256.png"
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    win = Window()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
