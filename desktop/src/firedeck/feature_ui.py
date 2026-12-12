"""Phase 2/3 Qt pages mixed into the FireDeck main window."""

from __future__ import annotations

import json
from collections import deque
from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFileSystemModel,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from .adb import Adb
from .apk import compatibility, inspect_apk
from .device_ops import (
    diagnostics,
    download,
    list_remote,
    process_list,
    remote_delete,
    remote_mkdir,
    remote_path,
    remote_rename,
    upload,
)
from .logs import parse_line, redact


def button(label, callback, primary=False):
    b = QPushButton(label)
    if primary:
        b.setObjectName("primary")
    b.clicked.connect(callback)
    return b


class ApkDropLine(QLineEdit):
    dropped = Signal(Path)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and any(
            u.toLocalFile().lower().endswith(".apk") for u in event.mimeData().urls()
        ):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [
            Path(u.toLocalFile())
            for u in event.mimeData().urls()
            if u.toLocalFile().lower().endswith(".apk")
        ]
        if paths:
            self.dropped.emit(paths[0])
            event.acceptProposedAction()


class FeaturePages:
    def _apk(self):
        w, layout = self.page(
            "APK installer",
            "Inspect an APK locally, compare it with the selected device, then install explicitly.",
        )
        row = QHBoxLayout()
        self.apk_path = ApkDropLine()
        self.apk_path.setReadOnly(True)
        self.apk_path.setPlaceholderText("Drop an APK here or browse…")
        self.apk_path.dropped.connect(self.select_apk)
        row.addWidget(self.apk_path, 1)
        row.addWidget(button("Browse APK", self.browse_apk))
        layout.addLayout(row)
        self.apk_details = QPlainTextEdit()
        self.apk_details.setReadOnly(True)
        self.apk_details.setPlainText("No APK selected.")
        layout.addWidget(self.apk_details, 1)
        self.apk_progress = QProgressBar()
        self.apk_progress.setRange(0, 1)
        self.apk_progress.setValue(0)
        layout.addWidget(self.apk_progress)
        layout.addWidget(button("Install on selected device", self.install_apk, True))
        self.apk_cancel = button("Cancel install", self.cancel_apk_install)
        self.apk_cancel.setEnabled(False)
        layout.addWidget(self.apk_cancel)
        self.apk_process = None
        self.apk_cancelled = False
        self.stack.addWidget(w)

    def browse_apk(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select APK", str(Path.home()), "Android packages (*.apk)"
        )
        if path:
            self.select_apk(Path(path))

    def select_apk(self, path: Path):
        try:
            info = inspect_apk(path)
        except Exception as e:
            return self.show_error(str(e))
        self.selected_apk = info
        self.apk_path.setText(str(info.path))
        try:
            sdk = int(self.inventory.get("api", "0"))
        except ValueError:
            sdk = 0
        abis = self.inventory.get("abi", "").split(",")
        available = (
            self.current_sample.data_available_kib
            if getattr(self, "current_sample", None)
            else None
        )
        issues = (
            compatibility(info, sdk, abis, available)
            if sdk
            else ["Select a device to check compatibility"]
        )
        rows = [
            f"Package: {info.package or 'Unavailable'}",
            f"Version: {info.version_name or 'Unavailable'} ({info.version_code if info.version_code is not None else 'Unavailable'})",
            f"Minimum API: {info.min_sdk if info.min_sdk is not None else 'Unavailable'}",
            f"Target API: {info.target_sdk if info.target_sdk is not None else 'Unavailable'}",
            f"ABIs: {', '.join(info.abis) if info.abis else 'No native libraries found'}",
            f"Size: {info.size_bytes / 1048576:.1f} MiB",
            f"Device free /data: {available / 1024:.0f} MiB"
            if available is not None
            else "Device free /data: Unavailable",
            "Signature certificate: Not inspected (optional Android SDK tool required)",
            "Compatibility: " + ("; ".join(issues) if issues else "No detected incompatibility"),
        ]
        self.apk_details.setPlainText("\n".join(rows))
        self.apk_issues = issues

    def install_apk(self):
        if self.apk_process and self.apk_process.state() != QProcess.ProcessState.NotRunning:
            return self.show_error("An APK install is already running")
        info = getattr(self, "selected_apk", None)
        if not info:
            return self.show_error("Select an APK first")
        if not self.connected:
            return self.show_error("Select an online device")
        self.select_apk(info.path)
        if self.apk_issues:
            return self.show_error("Resolve the compatibility warnings before installing")
        reply = QMessageBox.question(
            self,
            "Install APK",
            f"Install {info.package or info.path.name} on the selected device?\nOnly install APKs you trust.",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        serial = self.serial
        self.apk_progress.setRange(0, 0)
        self.apk_cancelled = False
        self.apk_cancel.setEnabled(True)
        self.apk_process = QProcess(self)
        process = self.apk_process
        process.finished.connect(lambda code, status: self._apk_finished(process, serial, code))
        process.errorOccurred.connect(lambda error: self._apk_error(process))
        process.start("adb", ["-s", serial, "install", "-r", str(info.path)])
        self.status.showMessage("Installing APK…")
        QTimer.singleShot(300000, lambda: self._apk_timeout(process))

    def _apk_timeout(self, process):
        if process is self.apk_process and process.state() != QProcess.ProcessState.NotRunning:
            self.cancel_apk_install()
            self.show_error("APK install timed out after five minutes")

    def _apk_error(self, process):
        if process is not self.apk_process:
            return
        self.apk_progress.setRange(0, 1)
        self.apk_progress.setValue(0)
        self.apk_cancel.setEnabled(False)
        self.apk_process = None
        self.show_error(process.errorString())

    def _apk_finished(self, process, serial, code):
        if process is not self.apk_process:
            return
        output = bytes(process.readAllStandardOutput()).decode("utf-8", "replace")
        error = bytes(process.readAllStandardError()).decode("utf-8", "replace")
        self.apk_progress.setRange(0, 1)
        self.apk_cancel.setEnabled(False)
        if self.apk_cancelled:
            self.apk_progress.setValue(0)
            self.status.showMessage("APK install cancelled", 6000)
        elif code == 0 and "Success" in output:
            self.apk_progress.setValue(1)
            self.status.showMessage("APK installed successfully", 8000)
            if serial == self.serial:
                self.refresh_apps()
        else:
            self.apk_progress.setValue(0)
            self.show_error((error or output or f"ADB exit {code}").strip()[:300])
        self.apk_process = None

    def cancel_apk_install(self):
        process = self.apk_process
        if process and process.state() != QProcess.ProcessState.NotRunning:
            self.apk_cancelled = True
            process.terminate()
            process.waitForFinished(2000)
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
                process.waitForFinished(2000)

    def _files(self):
        w, layout = self.page(
            "Files",
            "Browse local files and shared Fire TV storage. Device operations stay within /sdcard.",
        )
        split = QSplitter(Qt.Horizontal)
        layout.addWidget(split, 1)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 6, 0)
        lrow = QHBoxLayout()
        self.local_path = QLineEdit(str(Path.home()))
        self.local_path.returnPressed.connect(self.refresh_local)
        lrow.addWidget(self.local_path, 1)
        lrow.addWidget(button("Open", self.refresh_local))
        ll.addLayout(lrow)
        self.local_model = QFileSystemModel(self)
        self.local_model.setRootPath(str(Path.home()))
        self.local_tree = QTreeView()
        self.local_tree.setModel(self.local_model)
        self.local_tree.setRootIndex(self.local_model.index(str(Path.home())))
        self.local_tree.setSortingEnabled(True)
        self.local_tree.doubleClicked.connect(self.local_open)
        ll.addWidget(self.local_tree, 1)
        ll.addWidget(button("Upload selected →", self.upload_file))
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(6, 0, 0, 0)
        rrow = QHBoxLayout()
        self.remote_dir = QLineEdit("/sdcard/Download")
        self.remote_dir.returnPressed.connect(self.refresh_remote)
        rrow.addWidget(self.remote_dir, 1)
        rrow.addWidget(button("Open", self.refresh_remote))
        rl.addLayout(rrow)
        self.remote_list = QListWidget()
        self.remote_list.itemDoubleClicked.connect(self.remote_open)
        rl.addWidget(self.remote_list, 1)
        self.remote_search = QLineEdit()
        self.remote_search.setPlaceholderText("Filter this device folder…")
        self.remote_search.textChanged.connect(self.filter_remote)
        rl.addWidget(self.remote_search)
        actions = QHBoxLayout()
        actions.addWidget(button("← Download", self.download_file))
        actions.addWidget(button("New folder", self.mkdir_remote))
        actions.addWidget(button("Rename", self.rename_remote))
        actions.addWidget(button("Delete", self.delete_remote))
        rl.addLayout(actions)
        split.addWidget(right)
        split.setSizes([500, 500])
        self.stack.addWidget(w)

    def refresh_local(self):
        p = Path(self.local_path.text()).expanduser()
        if not p.is_dir():
            return self.show_error("Local directory does not exist")
        self.local_tree.setRootIndex(self.local_model.index(str(p.resolve())))

    def local_open(self, index):
        path = Path(self.local_model.filePath(index))
        if path.is_dir():
            self.local_path.setText(str(path))
            self.refresh_local()

    def refresh_remote(self):
        if not self.connected:
            return self.show_error("Select an online device")
        try:
            path = remote_path(self.remote_dir.text().strip())
        except ValueError as e:
            return self.show_error(str(e))
        serial = self.serial
        self.remote_list.clear()
        self.remote_list.addItem("Loading…")

        def done(rows):
            if serial != self.serial:
                return
            self.remote_list.clear()
            if path != "/sdcard":
                self.remote_list.addItem("↰  ..")
                self.remote_list.item(0).setData(Qt.UserRole, ("..", True, None))
            for name, is_dir, size in rows:
                label = (
                    ("📁  " if is_dir else "▤  ")
                    + name
                    + (f"  ·  {size / 1024:.0f} KiB" if size is not None and not is_dir else "")
                )
                self.remote_list.addItem(label)
                self.remote_list.item(self.remote_list.count() - 1).setData(
                    Qt.UserRole, (name, is_dir, size)
                )
            self.filter_remote()

        self.work(lambda: list_remote(Adb(serial), path), done)

    def filter_remote(self, *args):
        query = self.remote_search.text().lower()
        for i in range(self.remote_list.count()):
            item = self.remote_list.item(i)
            entry = item.data(Qt.UserRole)
            item.setHidden(bool(entry and entry[0] != ".." and query not in entry[0].lower()))

    def remote_open(self, item):
        entry = item.data(Qt.UserRole)
        if not entry or not entry[1]:
            return
        current = remote_path(self.remote_dir.text())
        self.remote_dir.setText(
            str(Path(current).parent) if entry[0] == ".." else current.rstrip("/") + "/" + entry[0]
        )
        self.refresh_remote()

    def _remote_selection(self):
        item = self.remote_list.currentItem()
        entry = item.data(Qt.UserRole) if item else None
        if not entry or entry[0] == "..":
            raise ValueError("Select a device file")
        return remote_path(self.remote_dir.text().rstrip("/") + "/" + entry[0]), entry

    def upload_file(self):
        if not self.connected:
            return self.show_error("Select an online device")
        index = self.local_tree.currentIndex()
        source = Path(self.local_model.filePath(index))
        if not source.is_file():
            return self.show_error("Select a local file")
        dest = remote_path(self.remote_dir.text().rstrip("/") + "/" + source.name)
        existing = [
            self.remote_list.item(i).data(Qt.UserRole) for i in range(self.remote_list.count())
        ]
        if any(entry and entry[0] == source.name for entry in existing):
            if (
                QMessageBox.question(
                    self, "Overwrite device file", f"Overwrite {source.name} on the Fire TV?"
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
        serial = self.serial
        self.status.showMessage("Uploading…")
        self.work(
            lambda: upload(Adb(serial), source, dest),
            lambda result: (self.status.showMessage(result, 7000), self.refresh_remote()),
        )

    def download_file(self):
        try:
            source, entry = self._remote_selection()
        except ValueError as e:
            return self.show_error(str(e))
        if entry[1]:
            return self.show_error("Select a file, not a folder")
        target = Path(self.local_path.text()).expanduser() / entry[0]
        serial = self.serial
        if (
            target.exists()
            and QMessageBox.question(self, "Overwrite local file", f"Overwrite {target.name}?")
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.status.showMessage("Downloading…")
        self.work(
            lambda: download(Adb(serial), source, target),
            lambda result: self.status.showMessage(result, 7000),
        )

    def mkdir_remote(self):
        name, ok = QInputDialog.getText(self, "New device folder", "Folder name")
        if not ok or not name:
            return
        if "/" in name or name in (".", ".."):
            return self.show_error("Enter a single folder name")
        path = remote_path(self.remote_dir.text().rstrip("/") + "/" + name)
        serial = self.serial
        self.work(lambda: remote_mkdir(Adb(serial), path), lambda _: self.refresh_remote())

    def rename_remote(self):
        try:
            source, entry = self._remote_selection()
        except ValueError as e:
            return self.show_error(str(e))
        name, ok = QInputDialog.getText(self, "Rename device file", "New name", text=entry[0])
        if not ok or not name:
            return
        if "/" in name or name in (".", ".."):
            return self.show_error("Enter a single name")
        target = remote_path(self.remote_dir.text().rstrip("/") + "/" + name)
        serial = self.serial
        self.work(
            lambda: remote_rename(Adb(serial), source, target), lambda _: self.refresh_remote()
        )

    def delete_remote(self):
        try:
            source, entry = self._remote_selection()
        except ValueError as e:
            return self.show_error(str(e))
        if (
            QMessageBox.question(
                self,
                "Delete device file",
                f"Delete {entry[0]} from the Fire TV? This cannot be undone.",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        serial = self.serial
        self.work(
            lambda: remote_delete(Adb(serial), source, entry[1]), lambda _: self.refresh_remote()
        )

    def _processes(self):
        w, layout = self.page(
            "Processes",
            "Read-only process snapshot. RSS is reported by the device; CPU per process is unavailable here.",
        )
        layout.addWidget(button("Refresh processes", self.refresh_processes))
        self.process_table = QTableWidget(0, 5)
        self.process_table.setHorizontalHeaderLabels(
            ["PID", "Name", "RSS (KiB)", "State", "Foreground"]
        )
        self.process_table.horizontalHeader().setStretchLastSection(True)
        self.process_table.setSortingEnabled(True)
        layout.addWidget(self.process_table, 1)
        self.stack.addWidget(w)

    def refresh_processes(self):
        if not self.connected:
            return self.show_error("Select an online device")
        serial = self.serial

        def done(rows):
            if serial != self.serial:
                return
            self.process_table.setSortingEnabled(False)
            self.process_table.setRowCount(len(rows))
            foreground = self.current_sample.foreground_app if self.current_sample else None
            for i, row in enumerate(rows):
                values = (*row, "Yes" if foreground and row[1].startswith(foreground) else "")
                for j, val in enumerate(values):
                    self.process_table.setItem(
                        i, j, QTableWidgetItem(str(val) if val is not None else "Unavailable")
                    )
            self.process_table.setSortingEnabled(True)

        self.work(lambda: process_list(Adb(serial)), done)

    def _performance(self):
        from .ui import Sparkline

        w, layout = self.page(
            "Performance history",
            "SQLite samples are stored locally and grouped by application session.",
        )
        row = QHBoxLayout()
        row.addWidget(button("Refresh history", self.refresh_history))
        row.addWidget(button("Export CSV", lambda: self.export_history("csv")))
        row.addWidget(button("Export JSON", lambda: self.export_history("json")))
        row.addWidget(QLabel("Retention"))
        self.retention = QComboBox()
        self.retention.addItems(["7 days", "30 days", "90 days"])
        self.retention.setCurrentText(f"{self.telemetry.retention_days} days")
        self.retention.currentTextChanged.connect(self.set_retention)
        row.addWidget(self.retention)
        row.addStretch()
        layout.addLayout(row)
        self.history_chart = Sparkline()
        layout.addWidget(self.history_chart)
        self.history_table = QTableWidget(0, 7)
        self.history_table.setHorizontalHeaderLabels(
            [
                "Time (UTC)",
                "Session",
                "CPU %",
                "Available RAM KiB",
                "Swap used KiB",
                "Storage available KiB",
                "Foreground app",
            ]
        )
        self.history_table.verticalHeader().setVisible(False)
        for column, width in enumerate((150, 80, 65, 130, 118, 150)):
            self.history_table.setColumnWidth(column, width)
        self.history_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.history_table, 1)
        self.stack.addWidget(w)

    def set_retention(self, label):
        if not label:
            return
        days = int(label.split()[0])
        self.config.data["retention_days"] = days
        self.config.save()
        self.work(
            lambda: self.telemetry.prune(days),
            lambda _: self.status.showMessage(f"Retention set to {days} days", 4000),
        )

    def refresh_history(self):
        serial = self.serial

        def done(rows):
            self.history_table.setRowCount(len(rows))
            self.history_chart.values.clear()
            for row in reversed(rows):
                self.history_chart.add(row["cpu_percent"])
            for i, row in enumerate(rows):
                values = [
                    row["timestamp"][:19].replace("T", " "),
                    row["session"][:8],
                    f"{row['cpu_percent']:.1f}" if row["cpu_percent"] is not None else None,
                    row["mem_available_kib"],
                    row["swap_used_kib"],
                    row["data_available_kib"],
                    row["foreground_app"],
                ]
                for j, v in enumerate(values):
                    self.history_table.setItem(
                        i, j, QTableWidgetItem(str(v) if v is not None else "Unavailable")
                    )

        self.work(lambda: self.telemetry.recent(serial, 250), done)

    def export_history(self, ext):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export telemetry",
            str(Path.home() / f"firedeck-telemetry.{ext}"),
            f"{ext.upper()} (*.{ext})",
        )
        if not path:
            return
        self.work(
            lambda: self.telemetry.export(Path(path), self.serial),
            lambda count: self.status.showMessage(f"Exported {count} samples", 6000),
        )

    def _logs(self):
        w, layout = self.page(
            "Logs",
            "Live ADB logcat. Display and exports redact common secrets, URLs, addresses and IPs.",
        )
        top = QHBoxLayout()
        self.log_buffer_choice = QComboBox()
        self.log_buffer_choice.addItems(["main", "system", "crash", "events"])
        top.addWidget(self.log_buffer_choice)
        top.addWidget(button("Start", self.start_logs, True))
        top.addWidget(button("Stop", self.stop_logs))
        top.addWidget(button("Pause / resume", self.toggle_logs))
        top.addWidget(button("Export view", self.export_logs))
        layout.addLayout(top)
        filters = QHBoxLayout()
        self.log_search = QLineEdit()
        self.log_search.setPlaceholderText("Search or package")
        self.log_search.textChanged.connect(self.render_logs)
        filters.addWidget(self.log_search, 1)
        self.log_pid = QLineEdit()
        self.log_pid.setPlaceholderText("PID")
        self.log_pid.setFixedWidth(80)
        self.log_pid.textChanged.connect(self.render_logs)
        filters.addWidget(self.log_pid)
        self.log_severity = QComboBox()
        self.log_severity.addItems(["All", "V", "D", "I", "W", "E", "F"])
        self.log_severity.currentTextChanged.connect(self.render_logs)
        filters.addWidget(self.log_severity)
        layout.addLayout(filters)
        layout.addWidget(button("Capture BitChord diagnostic bundle", self.capture_bitchord))
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(2000)
        layout.addWidget(self.log_view, 1)
        self.log_entries = deque(maxlen=2000)
        self.log_partial = b""
        self.log_process = None
        self.log_paused = False
        self.log_redraw = QTimer(self)
        self.log_redraw.setSingleShot(True)
        self.log_redraw.timeout.connect(self.render_logs)
        self.stack.addWidget(w)

    def start_logs(self):
        if not self.connected:
            return self.show_error("Select an online device")
        self.stop_logs()
        self.log_entries.clear()
        self.log_view.clear()
        self.log_partial = b""
        self.log_process = QProcess(self)
        self.log_process.readyReadStandardOutput.connect(self.read_logs)
        self.log_process.errorOccurred.connect(
            lambda _: self.show_error(self.log_process.errorString())
        )
        self.log_process.start(
            "adb",
            [
                "-s",
                self.serial,
                "logcat",
                "-v",
                "threadtime",
                "-b",
                self.log_buffer_choice.currentText(),
            ],
        )
        self.status.showMessage("Log streaming started", 3000)

    def stop_logs(self):
        if self.log_process and self.log_process.state() != QProcess.ProcessState.NotRunning:
            self.log_process.terminate()
            self.log_process.waitForFinished(2000)
            if self.log_process.state() != QProcess.ProcessState.NotRunning:
                self.log_process.kill()
                self.log_process.waitForFinished(2000)
        self.status.showMessage("Log streaming stopped", 3000)

    def toggle_logs(self):
        self.log_paused = not self.log_paused
        self.status.showMessage("Log view paused" if self.log_paused else "Log view resumed", 3000)
        if not self.log_paused:
            self.render_logs()

    def read_logs(self):
        self.log_partial += bytes(self.log_process.readAllStandardOutput())
        parts = self.log_partial.split(b"\n")
        self.log_partial = parts.pop()
        for part in parts:
            self.log_entries.append(parse_line(part.decode("utf-8", "replace")))
        if not self.log_paused and not self.log_redraw.isActive():
            self.log_redraw.start(250)

    def filtered_logs(self):
        query = self.log_search.text().lower()
        pid = self.log_pid.text().strip()
        severity = self.log_severity.currentText()
        return [
            (f"[{e.category}] {e.raw}" if e.category else e.raw)
            for e in self.log_entries
            if (not query or query in e.raw.lower())
            and (not pid or str(e.pid) == pid)
            and (severity == "All" or e.severity == severity)
        ]

    def render_logs(self, *args):
        if not hasattr(self, "log_entries") or self.log_paused:
            return
        lines = self.filtered_logs()[-600:]
        self.log_view.setPlainText("\n".join(lines))
        self.log_view.verticalScrollBar().setValue(self.log_view.verticalScrollBar().maximum())

    def export_logs(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export displayed logs",
            str(Path.home() / "firedeck-logs.txt"),
            "Text files (*.txt)",
        )
        if path:
            Path(path).write_text("\n".join(self.filtered_logs()) + "\n")
            self.status.showMessage("Redacted logs exported", 5000)

    def capture_bitchord(self):
        if not self.connected:
            return self.show_error("Select an online device")
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save BitChord diagnostics",
            str(Path.home() / "bit-chord-diagnostics.txt"),
            "Text files (*.txt)",
        )
        if not path:
            return
        serial = self.serial

        def collect():
            adb = Adb(serial)
            sections = {}
            for label, cmd in [
                ("process", "pidof com.music.bitchord.tv"),
                ("system memory", "cat /proc/meminfo"),
                ("app memory", "dumpsys meminfo com.music.bitchord.tv"),
                ("cpu", "cat /proc/stat"),
                ("crash buffer", "logcat -d -b crash -t 200"),
                ("events buffer", "logcat -d -b events -t 200"),
            ]:
                try:
                    sections[label] = redact(adb.shell(cmd, timeout=25))[:200000]
                except Exception as e:
                    sections[label] = "Unavailable: " + redact(str(e))
            Path(path).write_text(
                "\n\n".join("## " + k + "\n" + v for k, v in sections.items()) + "\n"
            )
            return path

        self.work(
            collect, lambda p: self.status.showMessage(f"Diagnostic bundle saved to {p}", 8000)
        )

    def _diagnostics(self):
        w, layout = self.page(
            "Diagnostics",
            "Read-only hardware, firmware, memory, WebView, display and security inventory.",
        )
        row = QHBoxLayout()
        row.addWidget(button("Refresh diagnostics", self.refresh_diagnostics))
        row.addWidget(button("Export report", self.export_diagnostics))
        row.addStretch()
        layout.addLayout(row)
        self.diagnostics_view = QPlainTextEdit()
        self.diagnostics_view.setReadOnly(True)
        layout.addWidget(self.diagnostics_view, 1)
        self.diagnostic_data = {}
        self.stack.addWidget(w)

    def refresh_diagnostics(self):
        if not self.connected:
            return self.show_error("Select an online device")
        serial = self.serial
        self.diagnostics_view.setPlainText("Collecting read-only diagnostics…")

        def done(data):
            if serial != self.serial:
                return
            self.diagnostic_data = data
            self.diagnostics_view.setPlainText(
                "\n\n".join(k.replace("_", " ").title() + "\n" + v for k, v in data.items())
            )

        self.work(lambda: diagnostics(Adb(serial)), done)

    def export_diagnostics(self):
        if not self.diagnostic_data:
            return self.show_error("Refresh diagnostics first")
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export diagnostics",
            str(Path.home() / "firedeck-diagnostics.json"),
            "JSON (*.json)",
        )
        if path:
            Path(path).write_text(json.dumps(self.diagnostic_data, indent=2) + "\n")
            self.status.showMessage("Diagnostic report saved locally", 5000)
