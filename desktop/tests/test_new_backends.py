from pathlib import Path

import pytest

from firedeck.apk import ApkInfo, compatibility
from firedeck.device_ops import remote_path
from firedeck.logs import classify, parse_line, redact
from firedeck.metrics import Sample
from firedeck.telemetry import TelemetryStore


def test_remote_path_safety():
    assert remote_path("/sdcard/Download/a b.txt") == "/sdcard/Download/a b.txt"
    for path in ("/data/data/x", "/sdcard/../data", "/sdcard/a\nb", "/sdcardevil/x"):
        with pytest.raises(ValueError):
            remote_path(path)


def test_compatibility():
    info = ApkInfo(Path("/tmp/a.apk"), "x.y", "1", 1, 29, 36, None, ("arm64-v8a",), 1000)
    assert len(compatibility(info, 28, ["armeabi-v7a"], 0)) == 3


def test_telemetry(tmp_path):
    store = TelemetryStore(tmp_path / "m.db")
    store.add("test", Sample(20, 900000, 200000, 400000, 300000, 5000000, 1000000, 100, 37))
    rows = store.recent("test")
    assert rows[0]["cpu_percent"] == 20
    assert rows[0]["swap_used_kib"] == 100000
    p = tmp_path / "out.csv"
    assert store.export(p, "test") == 1
    assert "cpu_percent" in p.read_text()


def test_log_redaction_and_classification():
    e = parse_line(
        "12-12 17:00:00.123  123  456 E AndroidRuntime: FATAL EXCEPTION: token=secret 10.0.0.1"
    )
    assert e.pid == 123 and e.category == "Fatal exception"
    assert "secret" not in e.raw and "10.0.0.1" not in e.raw
    assert classify("Process com.example has died: fore TOP") == "Process death"
    assert "private" not in redact("Authorization: Bearer private")
    assert "sessionvalue" not in redact("Cookie: sid=sessionvalue; theme=dark")
