# Testing record

## Automated checks · 2026-12-12

- `PYTHONPATH=desktop/src QT_QPA_PLATFORM=offscreen pytest -q desktop/tests` → **14 passed**.
- Ruff lint and format checks pass on `desktop/src` and `desktop/tests`.
- Tests cover serial-scoped ADB calls, input validation, binary APK manifest parsing with a synthetic fixture, ABI/API compatibility, remote path safety and quoting, user-app uninstall protection, metrics and log parsers, SQLite history/export, private config persistence and Qt page construction.

## Connected Fire TV checks

Read-only or reversible checks on the authorized AFTSS: inventory and metrics, BitChord app detail (version 1.10.1; user app; launchable), shared-storage listing, process snapshot (262 rows at one reading), diagnostics fields, local BitChord TV APK inspection, screenshot PNG capture to a temporary file, live logcat streaming, and SQLite history display. The temporary screenshot and a short scrcpy MP4 recording were deleted after format checks. scrcpy 4.0 rendered the device and produced a valid short recording with audio disabled.

No APK installation, uninstall, force stop, remote deletion or firmware modification was used as a live test. The desktop's new pages also passed a headless Qt interaction smoke test with the connected device.

## Remaining verification

Test an APK installation with an explicitly selected test APK, file upload/download in a dedicated test directory, extended recording and reconnection behavior, and sustained performance after the public CI run. Destructive real-device tests must not be automated.
