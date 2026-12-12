"""Small local device profile store."""

import json
import os
from pathlib import Path


class Config:
    def __init__(self, path: Path | None = None):
        self.path = (
            path
            or Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
            / "firedeck"
            / "config.json"
        )
        self.data = {"profiles": {}, "selected": None, "poll_seconds": 4}
        if self.path.exists():
            try:
                self.data.update(json.loads(self.path.read_text()))
            except (OSError, ValueError):
                pass

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2))
        os.chmod(tmp, 0o600)
        tmp.replace(self.path)

    def remember(self, serial: str, name: str):
        self.data["profiles"][serial] = {"name": name or serial}
        self.data["selected"] = serial
        self.save()
