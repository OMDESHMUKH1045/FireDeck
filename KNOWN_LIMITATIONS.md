# Known limitations · 0.2.0

- The tested device is AFTSS on Fire OS 7. Other TV models are unverified.
- App labels, icons and installation sizes are often unavailable through the current ADB queries; package names remain the reliable fallback. Some system apps have no launchable activity.
- APK inspection reads manifest fields and native ABIs. It does not verify the full signing chain or resolve resource-based labels. Installs require explicit confirmation; no batch installer yet.
- File browsing is limited to `/sdcard` shared storage. Delete is nonrecursive; protected app sandboxes are out of scope. Transfers show an indeterminate busy state rather than byte-level progress and cannot yet be cancelled from the UI.
- Process view shows PID, name, RSS, state and an inferred foreground match. Per-process CPU is unavailable in the lightweight snapshot.
- Thermal data is unavailable from the tested device's exposed sensor path. Android permissions may also limit Wi-Fi, codec and package details.
- Log redaction uses patterns and can miss unusual secrets. Always inspect exported diagnostics before sharing.
- The BitChord playback failure remains unexplained. A fatal exception in an earlier saved log belonged to another app; low-memory-related lines do not prove BitChord was killed by memory pressure.
- scrcpy recording and screenshot capture may not work for DRM-protected content. Audio forwarding is disabled for the tested Android 9 device.
- Background scheduling, full session comparison, TV app, custom OS, RPM and AppImage are not implemented.
