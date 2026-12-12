# Hardware inventory

Observed 2026-12-12, read-only. Identifiers are from the selected device, not inferred from older products.

## Development laptop

Nobara Linux 44, kernel `7.2.6-201.nobara.fc44.x86_64`, Python 3.14.7, ADB 37.0.0p1, scrcpy 4.0, PySide6 and pytest installed. Physical RAM 7.6 GiB, swap 7.6 GiB; home filesystem 34 GiB free at discovery. No Android SDK/build tree was installed for this phase.

## Fire TV Stick HD (2024)

| Property | Observed value |
|---|---|
| Model | AFTSS |
| Codename and board | sheldon |
| Platform property | mt8695 |
| Android API | 28 (Android 9 / Fire OS 7 family) |
| ABI list | armeabi-v7a, armeabi |
| Firmware fingerprint | `Amazon/sheldon/sheldon:9/PS7718.5828N/[redacted-build-id]:user/amz-p,release-keys` |
| Kernel | 4.4.162+, built 2026-11-16 |
| Boot lock / Verified Boot | `1` / `green` |
| Physical RAM | 922,268 KiB |
| Swap | 393,212 KiB |
| `/data` total / available | 5,222,616 / 1,029,420 KiB at discovery |
| `MemAvailable` | 202,476 KiB at discovery; fluctuates |

The public fingerprint masks its trailing build identifier. The firmware version and device family remain visible for compatibility research.

Amazon's [2024 device specification](https://developer.amazon.com/docs/device-specs/device-specifications-fire-tv-streaming-media-player.html) identifies AFTSS as Fire TV Stick HD with Fire OS 7 and lists the commercial SoC as MT8695D. `ro.board.platform` reports `mt8695`; these names are not a hardware revision proof by themselves. Amazon's [model table](https://developer.amazon.com/docs/device-specs/identify-fire-tv-devices.html) also distinguishes the later 2026 HD device.
