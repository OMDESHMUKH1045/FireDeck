"""Device management operations layered on the serial-scoped ADB client."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from pathlib import Path

from .adb import PACKAGE_RE, Adb, AdbError


@dataclass(frozen=True)
class AppDetail:
    package: str
    version_name: str | None
    version_code: str | None
    system: bool
    running: bool
    launcher: bool | None
    paths: tuple[str, ...]


def app_detail(adb: Adb, package: str) -> AppDetail:
    if not PACKAGE_RE.fullmatch(package):
        raise ValueError("Invalid package")
    dump = adb.shell("dumpsys", "package", package, timeout=20)

    def first(pattern):
        m = re.search(pattern, dump, re.M)
        return m.group(1) if m else None

    paths = tuple(
        x.partition(":")[2]
        for x in adb.shell("pm", "path", package).splitlines()
        if x.startswith("package:")
    )
    system = package in {
        x.partition(":")[2]
        for x in adb.shell("pm", "list", "packages", "-s").splitlines()
        if x.startswith("package:")
    }
    try:
        running = bool(adb.shell("pidof", package).strip())
    except AdbError:
        running = False
    launcher = (
        "android.intent.category.LAUNCHER" in dump
        or "android.intent.category.LEANBACK_LAUNCHER" in dump
    )
    return AppDetail(
        package,
        first(r"versionName=([^\s]+)"),
        first(r"versionCode=(\d+)"),
        system,
        running,
        launcher,
        paths,
    )


def force_stop(adb: Adb, package: str) -> None:
    if not PACKAGE_RE.fullmatch(package):
        raise ValueError("Invalid package")
    if package not in adb.apps():
        raise AdbError("Only user-installed apps may be force-stopped")
    adb.shell("am", "force-stop", package)


def uninstall_user_app(adb: Adb, package: str) -> str:
    if not PACKAGE_RE.fullmatch(package):
        raise ValueError("Invalid package")
    if package not in adb.apps():
        raise AdbError("Only user-installed apps may be uninstalled")
    return adb.text(["uninstall", package], timeout=90)


def app_settings(adb: Adb, package: str) -> str:
    if not PACKAGE_RE.fullmatch(package):
        raise ValueError("Invalid package")
    return adb.shell(
        "am",
        "start",
        "-a",
        "android.settings.APPLICATION_DETAILS_SETTINGS",
        "-d",
        "package:" + package,
    )


def extract_apks(adb: Adb, package: str, target: Path) -> list[Path]:
    detail = app_detail(adb, package)
    if not detail.paths:
        raise AdbError("No accessible package path")
    target.mkdir(parents=True, exist_ok=True)
    files = []
    for i, path in enumerate(detail.paths):
        dest = target / (f"{package}-{i}.apk")
        adb._run(["pull", path, str(dest)], timeout=120)
        files.append(dest)
    return files


REMOTE_ROOT = "/sdcard"


def remote_path(path: str) -> str:
    if not isinstance(path, str) or not path.startswith(REMOTE_ROOT):
        raise ValueError("Only /sdcard is accessible")
    parts = path.split("/")
    if any(p in (".", "..") or "\x00" in p or "\n" in p for p in parts):
        raise ValueError("Unsafe remote path")
    normalized = "/".join(p for p in parts if p)
    result = "/" + normalized
    if result != REMOTE_ROOT and not result.startswith(REMOTE_ROOT + "/"):
        raise ValueError("Outside shared storage")
    return result


def list_remote(adb: Adb, path: str) -> list[tuple[str, bool, int | None]]:
    path = remote_path(path)
    output = adb.shell("ls -la " + shlex.quote(path), timeout=15)
    rows = []
    for line in output.splitlines():
        cols = line.split(maxsplit=7)
        if len(cols) < 8 or cols[7] in (".", ".."):
            continue
        try:
            size = int(cols[4])
        except ValueError:
            size = None
        rows.append((cols[7].split(" -> ")[0], cols[0].startswith("d"), size))
    return sorted(rows, key=lambda x: (not x[1], x[0].lower()))


def remote_mkdir(adb: Adb, path: str):
    path = remote_path(path)
    if path == REMOTE_ROOT:
        raise ValueError("Cannot modify storage root")
    adb.shell("mkdir -p " + shlex.quote(path))


def remote_rename(adb: Adb, source: str, target: str):
    source = remote_path(source)
    target = remote_path(target)
    if source == REMOTE_ROOT or target == REMOTE_ROOT:
        raise ValueError("Cannot modify storage root")
    try:
        adb.shell("test -e " + shlex.quote(target))
    except AdbError:
        pass
    else:
        raise AdbError("Destination already exists")
    adb.shell("mv " + shlex.quote(source) + " " + shlex.quote(target))


def remote_delete(adb: Adb, path: str, is_dir: bool = False):
    path = remote_path(path)
    if path == REMOTE_ROOT:
        raise ValueError("Cannot delete storage root")
    # No recursive deletion: directories must be empty.
    adb.shell(("rmdir " if is_dir else "rm ") + shlex.quote(path))


def upload(adb: Adb, source: Path, destination: str) -> str:
    source = source.expanduser().resolve()
    destination = remote_path(destination)
    if not source.is_file():
        raise ValueError("Select a local file")
    return adb.text(["push", str(source), destination], timeout=300)


def download(adb: Adb, source: str, destination: Path) -> str:
    source = remote_path(source)
    destination = destination.expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    return adb.text(["pull", source, str(destination)], timeout=300)


def process_list(adb: Adb) -> list[tuple[int, str, int | None, str]]:
    out = adb.shell("ps -A -o PID,NAME,RSS,STAT", timeout=15)
    result = []
    for line in out.splitlines()[1:]:
        cols = line.split()
        if len(cols) < 4:
            continue
        try:
            pid = int(cols[0])
            rss = int(cols[-2])
        except ValueError:
            continue
        result.append((pid, " ".join(cols[1:-2]), rss, cols[-1]))
    return result


def diagnostics(adb: Adb) -> dict[str, str]:
    data = adb.inventory()
    commands = {
        "memory": "cat /proc/meminfo",
        "storage": "df -k /data",
        "webview": "dumpsys webviewupdate",
        "network": "ip route",
        "display": "wm size",
        "codecs": "dumpsys media.player",
    }
    for key, cmd in commands.items():
        try:
            value = adb.shell(cmd, timeout=20)
            if key == "memory":
                value = "\n".join(
                    x
                    for x in value.splitlines()
                    if x.startswith(("MemTotal:", "MemAvailable:", "SwapTotal:", "SwapFree:"))
                )
            if key == "webview":
                value = "\n".join(
                    x
                    for x in value.splitlines()
                    if "com.amazon.webview" in x or "Current WebView package:" in x
                )[:1200]
            if key == "codecs":
                value = "Available; full codec dump omitted from report" if value else "Unavailable"
            if key == "network":
                value = "Route available" if value else "Unavailable"
            data[key] = value or "Unavailable"
        except AdbError:
            data[key] = "Unavailable"
    return data
