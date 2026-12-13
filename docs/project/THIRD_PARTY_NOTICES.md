# Third-party notices

The MIT license in [LICENSE](../../LICENSE) covers original FireDeck source and artwork in this repository. FireDeck does **not** bundle ADB, scrcpy, Qt, PySide6, Android firmware, Amazon applications, or third-party APKs.

| Component | Role | License / terms | Source |
|---|---|---|---|
| PySide6 and Qt for Python | Required desktop GUI dependency | Community distribution: LGPLv3/GPLv3; commercial alternative | [Qt for Python licensing](https://doc.qt.io/qtforpython-6.10/index.html) |
| Qt 6 | GUI toolkit used through PySide6 | License varies by module; common open-source option LGPLv3 | [Qt licensing](https://doc.qt.io/qt-6/licensing.html) |
| scrcpy | Optional external mirroring and recording executable | Apache License 2.0 | [Official project license](https://github.com/Genymobile/scrcpy/blob/master/LICENSE) |
| Android Debug Bridge | External device communication executable | Supplied separately as Android SDK Platform-Tools; review its distribution terms | [Android Platform-Tools](https://developer.android.com/tools/releases/platform-tools) |
| pytest | Development test dependency | MIT | [pytest project](https://github.com/pytest-dev/pytest/blob/main/LICENSE) |
| Ruff | Development lint and format tool | MIT | [Ruff project](https://github.com/astral-sh/ruff/blob/main/LICENSE) |

Downstream packagers are responsible for including applicable notices for dependencies they redistribute. No third-party logo, device firmware, or BitChord APK is included.
