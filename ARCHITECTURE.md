# Architecture

FireDeck Desktop is a native PySide6 application. Its current modules are:

| Module | Responsibility |
|---|---|
| `adb.py` | Explicit selected-serial ADB execution, validated input, timeouts and structured errors |
| `apk.py` | Read-only binary Android manifest and ABI inspection |
| `device_ops.py` | App, shared-storage, process and diagnostic operations layered on ADB |
| `metrics.py` | Low-cost procfs parsing and adaptive foreground/storage queries |
| `telemetry.py` | SQLite session history, retention and export |
| `logs.py` | Bounded log parsing, classification and best-effort redaction |
| `ui.py` / `feature_ui.py` | Native Qt pages, worker dispatch and scrcpy/logcat process lifecycle |
| `config.py` | Private local device profile and UI preference storage |

```mermaid
flowchart LR
  UI[Qt widgets] --> Jobs[Worker pool]
  Jobs --> ADB[Serial-scoped ADB client]
  ADB --> TV[Selected TV]
  Jobs --> Parse[Metrics, APK and process parsers]
  Parse --> UI
  Jobs --> DB[(Local SQLite)]
  UI --> Scrcpy[Managed scrcpy process]
  UI --> Logcat[Managed logcat process]
```

The dashboard samples CPU and RAM every four seconds by default. Storage and foreground app are sampled every twelfth poll; temperature is optional. SQLite writes are dispatched off the UI thread. The chart is a bounded 60-point view; the database has a configurable 7/30/90-day retention choice. Logcat display retains at most 2,000 lines and throttles repainting.

The design uses charcoal `#111317`, neutral panels `#1b1e23`, orange `#ff843a`, high-contrast text and native widgets. The original geometric flame-in-display icon is in `assets/brand/`.

FireDeck TV is a separate future Android app. FireDeck OS is a source and compatibility research track only; it does not share a runnable firmware component with the desktop application.
