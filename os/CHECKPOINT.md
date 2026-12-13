# FireDeck OS checkpoint · 2026-12-13

## Selected foundation

AOSP Android TV for virtual system development; the historical LineageOS 18.1 Sheldon device tree is a hardware adaptation reference. See [architecture](architecture.md) and the [compatibility matrix](../os-research/compatibility-matrix.md).

## Completed implementation

- Native `FireDeckHome` Android app source in `tv/app/`, with HOME intent, app grid, search, favourites, D-pad focus, clock, and basic system settings links.
- AOSP/Soong module definition and `product/firedeck_home.mk` inclusion fragment.
- Reproducible standalone APK script in `scripts/build-home.sh`.
- Saved hardware research reused; no physical ADB attempt performed.

## Build commands

From repository root, with Android SDK Platform 35 and Build Tools 35.0.0 installed:

```bash
./os/scripts/build-home.sh
```

The APK output and local signing key are ignored under `os/build/home/`. See [virtual-device workflow](virtual-device/README.md) for emulator commands.

## Actual results

- Android SDK command-line tools, Platform 35, Build Tools 35.0.0, Emulator 37.3.10 and Android TV x86_64 API 36 image installed outside the repository. Temurin JDK 17 supplied `javac` and `keytool`.
- `./os/scripts/build-home.sh` succeeded. `apksigner verify` passed with APK Signature Scheme v3; `aapt dump badging` reports `org.firedeck.home`, version 0.1.0, min API 28, target API 30, a leanback launch activity, and no touchscreen requirement. The development APK is 24 KiB.
- Android TV AVD `FireDeckTV` was created. The emulator started with software CPU emulation (`ANDROID_I_WANT_MY_TCG=yes`, `-accel off`), but remained **offline** after a bounded 120-second ADB wait. Android boot, APK installation, D-pad navigation, screenshots and runtime performance **were not verified**. The emulator was stopped after the attempt.
- No complete customized OS image was compiled. No physical ADB connection, device modification or physical benchmark was attempted.

## Current blockers

The laptop has 34 GiB free disk, 7.6 GiB RAM and four logical CPUs. `/dev/kvm` is absent; the emulator reported stalled guest CPU threads. A full AOSP checkout and OS image build exceed local resources. The physical AFTSS is powered off and its locked boot chain has no verified safe custom-image installation path.

## Next continuation

1. Enable KVM on a capable host or use a host with virtualization, then start `FireDeckTV` and wait for `sys.boot_completed=1`.
2. Install the built APK **to the emulator serial only** and verify app enumeration, search, favourites, D-pad focus, settings intents and screenshots.
3. Fix any runtime defects and measure emulator Home PSS/startup separately from physical measurements.
4. On a capable build host, integrate the module into a pinned AOSP TV product and build a custom virtual image.
5. Research exact current Sheldon kernel/vendor compatibility before any physical installation discussion.
