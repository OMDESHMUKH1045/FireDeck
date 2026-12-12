"""Bounded SQLite history for live device readings."""

from __future__ import annotations

import csv
import json
import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .metrics import Sample

FIELDS = (
    "timestamp",
    "session",
    "device",
    "cpu_percent",
    "mem_total_kib",
    "mem_available_kib",
    "swap_used_kib",
    "data_available_kib",
    "temperature_c",
    "uptime_seconds",
    "foreground_app",
)


class TelemetryStore:
    def __init__(self, path: Path | None = None, retention_days: int = 30):
        self.path = (
            path
            or Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))
            / "firedeck"
            / "telemetry.db"
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.retention_days = retention_days
        self.session = str(uuid.uuid4())
        with self._connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS samples (timestamp TEXT NOT NULL, session TEXT NOT NULL, device TEXT NOT NULL, cpu_percent REAL, mem_total_kib INTEGER, mem_available_kib INTEGER, swap_used_kib INTEGER, data_available_kib INTEGER, temperature_c REAL, uptime_seconds REAL, foreground_app TEXT)"
            )
            columns = {row[1] for row in db.execute("PRAGMA table_info(samples)")}
            if "foreground_app" not in columns:
                db.execute("ALTER TABLE samples ADD COLUMN foreground_app TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS idx_samples_time ON samples(timestamp)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_samples_session ON samples(session)")
            cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
            db.execute("DELETE FROM samples WHERE timestamp < ?", (cutoff,))
        os.chmod(self.path, 0o600)

    def _connect(self):
        return sqlite3.connect(self.path, timeout=5)

    def prune(self, days: int):
        if not 1 <= days <= 365:
            raise ValueError("Retention must be 1–365 days")
        self.retention_days = days
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        with self._connect() as db:
            db.execute("DELETE FROM samples WHERE timestamp < ?", (cutoff,))

    def add(self, device: str, s: Sample):
        swap = (
            s.swap_total_kib - s.swap_free_kib
            if s.swap_total_kib is not None and s.swap_free_kib is not None
            else None
        )
        values = (
            datetime.now(timezone.utc).isoformat(),
            self.session,
            device,
            s.cpu_percent,
            s.mem_total_kib,
            s.mem_available_kib,
            swap,
            s.data_available_kib,
            s.temperature_c,
            s.uptime_seconds,
            s.foreground_app,
        )
        with self._connect() as db:
            db.execute("INSERT INTO samples VALUES (?,?,?,?,?,?,?,?,?,?,?)", values)

    def recent(self, device: str | None = None, limit: int = 500):
        limit = max(1, min(limit, 10000))
        with self._connect() as db:
            db.row_factory = sqlite3.Row
            if device:
                rows = db.execute(
                    "SELECT * FROM samples WHERE device=? ORDER BY timestamp DESC LIMIT ?",
                    (device, limit),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT * FROM samples ORDER BY timestamp DESC LIMIT ?", (limit,)
                ).fetchall()
        return [dict(x) for x in rows]

    def export(self, path: Path, device: str | None = None):
        rows = list(reversed(self.recent(device, 10000)))
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() == ".json":
            path.write_text(json.dumps(rows, indent=2) + "\n")
        elif path.suffix.lower() == ".csv":
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows)
        else:
            raise ValueError("Choose .csv or .json")
        return len(rows)
