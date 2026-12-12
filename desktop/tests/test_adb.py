import subprocess

import pytest

from firedeck.adb import Adb, AdbError, parse_devices


class FakeRunner:
    def __init__(self, output=b"", code=0):
        self.calls = []
        self.output = output
        self.code = code

    def __call__(self, argv, *, timeout=15, input=None):
        self.calls.append(argv)
        return subprocess.CompletedProcess(
            argv, self.code, self.output, b"failure" if self.code else b""
        )


def test_device_parser_states():
    ds = parse_devices(
        "List of devices attached\n10.0.0.2:5555 device product:sheldon model:AFTSS transport_id:1\nABC unauthorized\n"
    )
    assert [(d.serial, d.state, d.model) for d in ds] == [
        ("10.0.0.2:5555", "device", "AFTSS"),
        ("ABC", "unauthorized", ""),
    ]


def test_scoped_commands_and_validation():
    runner = FakeRunner(b"OK")
    adb = Adb("10.0.0.2:5555", runner)
    assert adb.prop("ro.product.model") == "OK"
    assert runner.calls[-1] == [
        "adb",
        "-s",
        "10.0.0.2:5555",
        "shell",
        "getprop",
        "ro.product.model",
    ]
    with pytest.raises(ValueError):
        adb.launch("bad;rm -rf /")
    with pytest.raises(ValueError):
        Adb("bad;serial")
    with pytest.raises(ValueError):
        adb.connect("10.0.0.2;echo x")


def test_adb_error():
    with pytest.raises(AdbError, match="failure"):
        Adb("X", FakeRunner(code=1)).apps()
