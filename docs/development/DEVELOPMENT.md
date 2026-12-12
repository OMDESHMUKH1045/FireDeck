# Development

Run `./scripts/run-desktop.sh` from repository root. For tests, run `PYTHONPATH=desktop/src QT_QPA_PLATFORM=offscreen pytest -q desktop/tests`. The CI pipeline also runs `ruff check desktop/src desktop/tests`, `ruff format --check desktop/src desktop/tests`, and Python compile checks.

Keep device commands in `adb.py`/`device_ops.py`, parsing in `apk.py`/`metrics.py`/`logs.py`, persistence in `telemetry.py`, and UI in `ui.py`/`feature_ui.py`. Long operations must use the worker pool or a managed `QProcess`. Guard results against a device selection change and report missing data as unavailable.

Do not add raw shell interpolation, cloud requirements, system-package removal, protected data access or firmware actions. Physical tests should be reversible and use dedicated test data. `shared/`, `tv/`, `packaging/` and `os-research/` are separate work areas for later phases.
