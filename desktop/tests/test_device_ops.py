import pytest

from firedeck.adb import AdbError
from firedeck.device_ops import remote_rename, uninstall_user_app


class FakeAdb:
    def __init__(self, user_packages=()):
        self.user_packages = set(user_packages)
        self.calls = []

    def apps(self):
        return list(self.user_packages)

    def shell(self, *args):
        self.calls.append(args)
        if len(args) == 1 and args[0].startswith("test -e "):
            raise AdbError("missing")
        return ""

    def text(self, args, timeout=15):
        self.calls.append(tuple(args))
        return "Success"


def test_uninstall_requires_user_package():
    adb = FakeAdb({"org.example.user"})
    with pytest.raises(AdbError):
        uninstall_user_app(adb, "com.amazon.system")
    assert adb.calls == []
    assert uninstall_user_app(adb, "org.example.user") == "Success"
    assert adb.calls == [("uninstall", "org.example.user")]


def test_remote_rename_quotes_and_checks_destination():
    adb = FakeAdb()
    remote_rename(adb, "/sdcard/Download/old name", "/sdcard/Download/new name")
    assert adb.calls[0] == ("test -e '/sdcard/Download/new name'",)
    assert adb.calls[1] == ("mv '/sdcard/Download/old name' '/sdcard/Download/new name'",)
