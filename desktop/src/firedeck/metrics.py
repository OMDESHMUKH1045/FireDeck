"""Cheap metrics from procfs; unknown values remain None."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class Sample:
    cpu_percent: float | None
    mem_total_kib: int | None
    mem_available_kib: int | None
    swap_total_kib: int | None
    swap_free_kib: int | None
    data_total_kib: int | None
    data_available_kib: int | None
    uptime_seconds: float | None
    temperature_c: float | None = None
    foreground_app: str | None = None


def parse_meminfo(s: str) -> dict[str, int]:
    return {
        m.group(1): int(m.group(2))
        for line in s.splitlines()
        if (m := re.match(r"^([A-Za-z_()]+):\s+(\d+)\s+kB", line))
    }


def parse_cpu(s: str) -> tuple[int, int] | None:
    line = next((x for x in s.splitlines() if x.startswith("cpu ")), None)
    if not line:
        return None
    try:
        v = [int(x) for x in line.split()[1:]]
    except ValueError:
        return None
    if len(v) < 4:
        return None
    idle = v[3] + (v[4] if len(v) > 4 else 0)
    # guest and guest_nice are already included in user and nice.
    return sum(v[:8]), idle


def cpu_usage(previous: tuple[int, int] | None, current: tuple[int, int] | None) -> float | None:
    if previous is None or current is None:
        return None
    total = current[0] - previous[0]
    idle = current[1] - previous[1]
    return max(0.0, min(100.0, 100 * (total - idle) / total)) if total > 0 else None


def parse_df(s: str) -> tuple[int | None, int | None]:
    for line in s.splitlines()[1:]:
        cols = line.split()
        if len(cols) >= 6 and cols[-1] == "/data":
            try:
                return int(cols[1]), int(cols[3])
            except ValueError:
                pass
    return None, None


def parse_uptime(s: str) -> float | None:
    try:
        return float(s.split()[0])
    except (ValueError, IndexError):
        return None


def parse_temperature(s: str) -> float | None:
    try:
        x = float(s.strip())
        if x > 1000:
            x /= 1000
        return x if -20 <= x <= 150 else None
    except ValueError:
        return None


class Monitor:
    def __init__(self, adb):
        self.adb = adb
        self.previous_cpu = None
        self.count = 0
        self.last_storage = (None, None)
        self.last_foreground = None

    def sample(self) -> Sample:
        # One lightweight shell invocation; storage is refreshed every 12 samples.
        raw = self.adb.shell(
            "cat /proc/stat /proc/meminfo /proc/uptime; cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null; true",
            timeout=10,
        )
        lines = raw.splitlines()
        cpu = parse_cpu(raw)
        percent = cpu_usage(self.previous_cpu, cpu)
        self.previous_cpu = cpu
        mem = parse_meminfo(raw)
        uptime = next(
            (parse_uptime(x) for x in lines if re.match(r"^\d+\.\d+\s+\d+\.\d+$", x)), None
        )
        temp = parse_temperature(lines[-1]) if lines else None
        if self.count % 12 == 0:
            try:
                self.last_storage = parse_df(self.adb.shell("df", "-k", "/data"))
            except Exception:
                self.last_storage = (None, None)
            try:
                activity = self.adb.shell("dumpsys activity activities", timeout=15)
                match = re.search(
                    r"(?:mResumedActivity|ResumedActivity):.*?\bu\d+\s+([A-Za-z0-9_.]+)/", activity
                )
                self.last_foreground = match.group(1) if match else None
            except Exception:
                self.last_foreground = None
        self.count += 1
        return Sample(
            percent,
            mem.get("MemTotal"),
            mem.get("MemAvailable"),
            mem.get("SwapTotal"),
            mem.get("SwapFree"),
            *self.last_storage,
            uptime,
            temp,
            self.last_foreground,
        )
