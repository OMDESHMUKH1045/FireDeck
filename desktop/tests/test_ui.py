import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication

from firedeck.ui import Window


def test_window_pages(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    assert app is not None
    monkeypatch.setattr(Window, "refresh_devices", lambda self: None)
    win = Window()
    assert win.stack.count() == 11
    assert win.nav.count() == 11
    win.nav.setCurrentRow(2)
    assert win.crumb.text() == "Remote"
    win.close()


def test_apk_process_cancellation(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    assert app is not None
    monkeypatch.setattr(Window, "refresh_devices", lambda self: None)
    win = Window()
    process = QProcess(win)
    win.apk_process = process
    process.start("sleep", ["10"])
    assert process.waitForStarted(2000)
    win.cancel_apk_install()
    assert process.state() == QProcess.ProcessState.NotRunning
    win.close()
