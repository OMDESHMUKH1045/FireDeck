<div align="center">
  <img src="assets/brand/readme-hero.svg" alt="FireDeck — Your Fire TV. Your control center. Native Linux, ADB and scrcpy." width="1200" />
</div>

<div align="center">

**A local, native control center for Fire TV and Android TV devices.**

[![License: MIT](https://img.shields.io/badge/License-MIT-238636)](LICENSE) ![Linux](https://img.shields.io/badge/Linux-245997) ![Python](https://img.shields.io/badge/Python-563d86) ![PySide6](https://img.shields.io/badge/PySide6-116466) ![Android TV](https://img.shields.io/badge/Android%20TV-454b55) [![CI](https://github.com/OMDESHMUKH1045/FireDeck/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/OMDESHMUKH1045/FireDeck/actions/workflows/ci.yml)

[Quick start](#quick-start) · [Desktop features](#firedeck-desktop-features) · [Screenshots](#screenshots) · [Documentation](#documentation) · [Contributing](.github/CONTRIBUTING.md)

</div>

FireDeck connects to an ADB-authorized TV on your local network. It brings device monitoring, remote input, app inspection, file transfer, screen capture and diagnostics into one PySide6 desktop application. It does not require a cloud account or paid service.

> **Independent project:** FireDeck is not affiliated with or endorsed by Amazon or Google. Fire TV and Android are trademarks of their respective owners.

## Screenshots

These are captures of the running native desktop app with a connected Fire TV Stick HD. The readings are real, momentary device readings; unavailable sensors are labeled as such.

| Live overview | Persistent performance history |
|---|---|
| ![FireDeck overview](assets/screenshots/desktop-overview.png) | ![FireDeck performance history](assets/screenshots/performance-history.png) |

## FireDeck Desktop features

| Area | Current 0.2.0 behavior |
|---|---|
| Devices | ADB discovery, authorization/offline state, saved names, manual LAN connection, selected-serial scoping and retry |
| Monitoring | Live CPU, available RAM, swap, storage, uptime and optional temperature; SQLite history with session IDs, retention and CSV/JSON export |
| Remote | D-pad, Home, Back, Menu and media keys; keyboard shortcuts |
| Applications | Package list, version and system/user details, running/launcher checks, launch, confirmed force stop/restart/uninstall, settings, APK extraction and favourites |
| APK installer | Local binary manifest and ABI inspection, API/storage compatibility checks, explicit, cancellable install or reinstall |
| Files | Local and `/sdcard` browsing, upload/download, new folder, rename, nonrecursive delete and folder filter |
| Mirror and capture | scrcpy quality presets, screenshots, local preview and MP4 recording with audio disabled for Android 9 |
| Processes and logs | Read-only process RSS/state/foreground indication; bounded live logcat, filters, redacted export and BitChord diagnostic capture |
| Diagnostics | Hardware, firmware, memory, storage, WebView, display and boot security report |

Some Android properties and package resources are not available through ordinary ADB access. FireDeck shows **Unavailable** when it cannot obtain a reading. See [known limitations](docs/technical/KNOWN_LIMITATIONS.md).

## FireDeck OS — experimental development

FireDeck OS is the primary project track. AOSP Android TV is the virtual development foundation, and a native home component plus product inclusion fragment have been implemented. No complete OS image or physical installation is verified. See [OS development](os/README.md) and the [current checkpoint](os/CHECKPOINT.md).

## FireDeck TV — native system interface

The API 28+ [Home component](tv/app/) provides the portable television interface for the OS prototype: installed-app browsing, search, favourites, remote focus and initial settings links. A compiled development APK is kept local; virtual runtime verification remains pending.

## FireDeck Desktop — management utility

The existing 0.2.0 desktop application remains a management and diagnostic utility. Its feature set is summarized above; new desktop feature work is secondary to OS development.

## Supported devices

The physically tested target is **Amazon Fire TV Stick HD (2024), model AFTSS, Fire OS 7 / Android 9 (API 28)**. Other ADB-capable Fire TV and Android TV devices may work, but have not been verified. The device must have ADB debugging enabled and authorize the development computer.

## Requirements

- Linux desktop with Python 3.11 or newer
- PySide6 / Qt 6
- Android Debug Bridge (`adb`) on `PATH`
- Optional: scrcpy for mirroring and recording
- A trusted local network shared by the computer and TV

The desktop uses Python, Qt, SQLite from the standard library, and external ADB/scrcpy executables. There is no Electron runtime or hosted backend.

## Quick start

On a Linux system with PySide6, ADB and scrcpy already available:

```bash
./scripts/run-desktop.sh
```

For an isolated Python setup:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ./desktop
.venv/bin/firedeck
```

ADB and scrcpy remain separate system packages. See [installation details](docs/getting-started/INSTALLATION.md). The source run script remains available for development.

## ADB setup and usage

1. Enable ADB debugging in the Fire TV developer settings and connect the TV and laptop to the same trusted LAN.
2. Authorize the computer's ADB key when the TV prompts.
3. Check `adb devices -l`. FireDeck discovers existing connections; use **Devices** to enter a host and port when needed.
4. Select the intended device before using the dashboard, remote or other tools. Every device command is scoped to that ADB serial.

Use **Overview** for live readings, **Performance** for local history, **Applications** for package actions, **Files** for shared storage, **Logs** for redacted log inspection, and **Diagnostics** for a read-only report. Destructive app/file actions require confirmation; firmware actions are not offered.

## Architecture and performance

The [architecture](docs/development/ARCHITECTURE.md) separates the native Qt interface, serial-scoped ADB client, parsers, SQLite telemetry store and external scrcpy process. Device calls run in workers or a managed process so the UI stays responsive.

On the development laptop, a **30-second connected-dashboard sample** measured **122.3 MiB RSS** and **2.43% of one CPU core** with SQLite persistence enabled. This is a short measurement, not a sustained idle claim. See [benchmarks](docs/technical/BENCHMARKS.md) for context and the earlier 0.1.0 baseline.

## Roadmap

Next priorities: build and run FireDeck Home on an Android TV virtual device, then develop the AOSP TV product integration and measure component behavior. Sheldon hardware adaptation remains an evidence-gated research track. See the [roadmap](docs/project/ROADMAP.md), [OS development checkpoint](os/CHECKPOINT.md), and [OS feasibility report](os-research/feasibility-report.md).

## Security and privacy

FireDeck stores profiles and telemetry locally. It does not collect account credentials or send telemetry to a cloud service. ADB TCP access should remain on a trusted LAN. Logs may contain sensitive information, so the viewer and export redact common tokens, URLs, email addresses, MAC addresses and IPs; redaction is best effort. Review exports before sharing. See [security policy](.github/SECURITY.md).

## Contributing and license

See [contributing](.github/CONTRIBUTING.md), [support](.github/SUPPORT.md), and the issue templates. Original FireDeck source and artwork are under the [MIT License](LICENSE). Third-party components have their own terms; see [third-party notices](docs/project/THIRD_PARTY_NOTICES.md).

## Documentation

**Getting Started:** [Installation](docs/getting-started/INSTALLATION.md)

**Development:** [Development](docs/development/DEVELOPMENT.md) · [Testing](docs/development/TESTING.md) · [Architecture](docs/development/ARCHITECTURE.md)

**Technical:** [Hardware](docs/technical/HARDWARE.md) · [Benchmarks](docs/technical/BENCHMARKS.md) · [Known limitations](docs/technical/KNOWN_LIMITATIONS.md)

**Project:** [Roadmap](docs/project/ROADMAP.md) · [Changelog](docs/project/CHANGELOG.md) · [Third-party notices](docs/project/THIRD_PARTY_NOTICES.md)

**Community:** [Contributing](.github/CONTRIBUTING.md) · [Code of conduct](.github/CODE_OF_CONDUCT.md) · [Security](.github/SECURITY.md) · [Support](.github/SUPPORT.md)

## Acknowledgements

FireDeck builds on [Qt for Python](https://doc.qt.io/qtforpython-6/), [Android Debug Bridge](https://developer.android.com/tools/adb), and [scrcpy](https://github.com/Genymobile/scrcpy). The independent [BitChord](https://github.com/kushagrasinghx/BitChord) app is used only as a diagnostic case study; its APK and source are not included here.
