"""Logcat parsing and conservative redaction for display and export."""

from __future__ import annotations

import re
from dataclasses import dataclass

THREADTIME = re.compile(
    r"^(\d\d-\d\d\s+\d\d:\d\d:\d\d\.\d+)\s+(\d+)\s+(\d+)\s+([VDIWEF])\s+([^:]+):\s?(.*)$"
)
HEADER_SECRET = re.compile(
    r"(?i)\b(authorization|proxy-authorization|cookie|set-cookie)\b\s*[:=]\s*[^\n]+"
)
BEARER = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]+=*")
SECRET = re.compile(r"(?i)\b(token|api[_-]?key|password|session[_-]?id)\b\s*[:=]\s*([^\s,;]+)")
URL = re.compile(r"https?://\S+", re.I)
EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
MAC = re.compile(r"\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b", re.I)


@dataclass(frozen=True)
class LogEntry:
    timestamp: str | None
    pid: int | None
    severity: str | None
    tag: str | None
    message: str
    category: str | None
    raw: str


def redact(line: str) -> str:
    line = HEADER_SECRET.sub(lambda m: m.group(1) + "=[REDACTED]", line)
    line = BEARER.sub("Bearer [REDACTED]", line)
    line = SECRET.sub(lambda m: m.group(1) + "=[REDACTED]", line)
    line = URL.sub("[URL]", line)
    line = EMAIL.sub("[EMAIL]", line)
    line = MAC.sub("[MAC]", line)
    line = IP.sub("[IP]", line)
    return line


def classify(line: str) -> str | None:
    s = line.lower()
    patterns = [
        ("Fatal exception", "fatal exception"),
        ("ANR", "anr in "),
        ("Out of memory", "outofmemoryerror"),
        ("Native crash", "fatal signal"),
        ("Low memory clue", "lowmemorykiller"),
        ("Low memory clue", "lmkd"),
        ("Process death", "has died:"),
        ("Playback error", "playbackexception"),
        ("Playback error", "player error"),
        ("WebView error", "webview"),
        ("Media error", "mediacodec"),
    ]
    return next((name for name, pat in patterns if pat in s), None)


def parse_line(line: str) -> LogEntry:
    safe = redact(line.rstrip("\n"))
    m = THREADTIME.match(safe)
    if m:
        ts, pid, tid, sev, tag, msg = m.groups()
        return LogEntry(ts, int(pid), sev, tag.strip(), msg, classify(safe), safe)
    return LogEntry(None, None, None, None, safe, classify(safe), safe)
