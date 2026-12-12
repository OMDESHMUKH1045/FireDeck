# Installation

The development laptop already had Python 3.14, PySide6, ADB and scrcpy installed. No Android SDK or ROM build environment is needed for FireDeck Desktop.

## From source

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ./desktop
.venv/bin/firedeck
```

Install `adb` and optional `scrcpy` separately with your Linux distribution. The source runner `./scripts/run-desktop.sh` is also available when PySide6 is installed for the system Python.

Enable ADB debugging on the TV, connect both devices to a trusted LAN, and accept the computer authorization prompt. Check `adb devices -l`; FireDeck then discovers the connection. Use the **Devices** page for manual host/port connection. Scrcpy 4.0 was tested on the development laptop; verify options against your installed version if mirroring fails.

RPM/AppImage installers are planned. The `release.yml` workflow checks source and wheel packages; it does not publish an installer or GitHub release automatically.
