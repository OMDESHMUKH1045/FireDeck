"""Typed, serial-scoped ADB operations. No shell interpolation on the host."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
PACKAGE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+$")
HOST_RE = re.compile(r"^(?:[A-Za-z0-9.-]+|\[[0-9a-fA-F:]+\])$")


class AdbError(RuntimeError):
    pass


@dataclass(frozen=True)
class Device:
    serial: str
    state: str
    model: str = ""
    product: str = ""


class Runner(Protocol):
    def __call__(
        self, argv: list[str], *, timeout: float = 15, input: bytes | None = None
    ) -> subprocess.CompletedProcess[bytes]: ...


def default_runner(
    argv: list[str], *, timeout: float = 15, input: bytes | None = None
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        argv,
        input=input,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )


def parse_devices(output: str) -> list[Device]:
    devices = []
    for line in output.splitlines():
        m = re.match(r"^(\S+)\s+(device|offline|unauthorized|recovery|sideload)\b(.*)$", line)
        if m:
            serial, state, tail = m.groups()
            parts = dict(re.findall(r"\b(model|product):([^\s]+)", tail))
            devices.append(Device(serial, state, parts.get("model", ""), parts.get("product", "")))
    return devices


class Adb:
    def __init__(self, serial: str | None = None, runner: Runner = default_runner):
        if serial is not None and not SERIAL_RE.fullmatch(serial):
            raise ValueError("Invalid ADB serial")
        self.serial = serial
        self.runner = runner

    def _run(
        self,
        args: list[str],
        *,
        timeout: float = 15,
        input: bytes | None = None,
        scoped: bool = True,
    ) -> bytes:
        if scoped and not self.serial:
            raise AdbError("Select a device first")
        argv = ["adb"] + (["-s", self.serial] if scoped else []) + args
        try:
            p = self.runner(argv, timeout=timeout, input=input)
        except subprocess.TimeoutExpired as exc:
            raise AdbError(f"ADB timed out after {timeout:g} seconds") from exc
        except FileNotFoundError as exc:
            raise AdbError("ADB is not installed or not on PATH") from exc
        if p.returncode:
            err = p.stderr.decode("utf-8", "replace").strip()
            raise AdbError(err or f"ADB exited with status {p.returncode}")
        return p.stdout

    def text(self, args: list[str], *, timeout: float = 15, scoped: bool = True) -> str:
        return self._run(args, timeout=timeout, scoped=scoped).decode("utf-8", "replace").strip()

    def devices(self) -> list[Device]:
        return parse_devices(self.text(["devices", "-l"], scoped=False))

    def connect(self, host: str, port: int = 5555) -> str:
        if not HOST_RE.fullmatch(host) or not 1 <= port <= 65535:
            raise ValueError("Enter a valid host and port")
        return self.text(["connect", f"{host}:{port}"], timeout=12, scoped=False)

    def shell(self, *args: str, timeout: float = 15) -> str:
        return self.text(["shell", *args], timeout=timeout)

    def prop(self, name: str) -> str:
        if not re.fullmatch(r"ro\.[A-Za-z0-9._-]+", name):
            raise ValueError("Only read-only properties are supported")
        return self.shell("getprop", name)

    def key(self, code: int) -> None:
        if code not in {3, 4, 19, 20, 21, 22, 23, 82, 85, 87, 88, 89, 90}:
            raise ValueError("Unsupported key code")
        self.shell("input", "keyevent", str(code))

    def apps(self) -> list[str]:
        return sorted(
            x.partition(":")[2]
            for x in self.shell("pm", "list", "packages", "-3").splitlines()
            if x.startswith("package:")
        )

    def all_apps(self) -> list[str]:
        return sorted(
            x.partition(":")[2]
            for x in self.shell("pm", "list", "packages").splitlines()
            if x.startswith("package:")
        )

    def launch(self, package: str) -> str:
        if not PACKAGE_RE.fullmatch(package):
            raise ValueError("Invalid package name")
        return self.shell("monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1")

    def screenshot(self, target: Path) -> Path:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self._run(["exec-out", "screencap", "-p"], timeout=20))
        return target

    def inventory(self) -> dict[str, str]:
        names = {
            "model": "ro.product.model",
            "device": "ro.product.device",
            "board": "ro.product.board",
            "platform": "ro.board.platform",
            "android": "ro.build.version.release",
            "api": "ro.build.version.sdk",
            "abi": "ro.product.cpu.abilist",
            "fingerprint": "ro.build.fingerprint",
            "bootloader_locked": "ro.boot.flash.locked",
            "verified_boot": "ro.boot.verifiedbootstate",
        }
        data = {key: self.prop(prop) for key, prop in names.items()}
        data["kernel"] = self.shell("uname", "-a")
        return data
