# Candidate OS comparison

| Candidate | APK support | Hardware/driver outlook | Build cost | Current decision |
|---|---|---|---|---|
| Existing Fire OS 7 | Confirmed on unit | Full working vendor stack | None | Production base for Desktop and TV app |
| LineageOS 18.1 Android TV | Android APKs in principle | Historical sheldon release, exact 2024/firmware support unverified | High | Source research only |
| AOSP Android TV | Android APKs in principle | Vendor HAL/blobs and boot path unresolved | Very high | Emulator/source experiments only |
| Embedded Linux | Android APKs require translation layer | Graphics, Wi-Fi, audio, decoder work unresolved | Very high | Long-term research |
| LibreELEC | No native Android APK runtime | No exact-device port verified | High | Poor fit for current app goal |

[Historical Sheldon LineageOS releases](https://github.com/mt8695/android_device_amazon_sheldon/releases) exist from 2022. They precede the 2024 retail model and the observed 2026 firmware. A matching codename is useful evidence for source analysis, not an installability guarantee.
