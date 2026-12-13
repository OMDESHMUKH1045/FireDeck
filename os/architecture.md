# Foundation and architecture · 2026-12-13

## Foundation decision

Use **AOSP Android TV** for virtual development and portable FireDeck components. Keep the historical **LineageOS 18.1 Sheldon** tree as a hardware adaptation reference. AOSP provides the Android framework, ART, package manager, media stack and a current Android TV emulator image. The FireDeck Home module uses only public Android APIs and targets API 28 and later. The [`firedeck_home.mk`](product/firedeck_home.mk) fragment can be included in an AOSP-derived TV product, but no full product or image build has been verified.

This choice preserves native APK compatibility and allows component testing without the physical Fire TV. A full AOSP checkout is infeasible on the current laptop: 34 GiB free disk, 7.6 GiB RAM, four logical CPUs and no detected KVM. [AOSP's current build guidance](https://source.android.com/docs/setup/start/requirements) specifies at least 400 GiB disk and 64 GiB RAM. Emulator performance on x86_64 does not predict MT8695 performance.

The [2022 Sheldon LineageOS releases](https://github.com/mt8695/android_device_amazon_sheldon/releases) establish a historical port, but the [device tree](https://github.com/mt8695/android_device_amazon_sheldon/tree/lineage-18.1) has an older Fire OS 7.0 fingerprint, `sheldon_defconfig`, `kernel/amazon/mt8695` dependency, vendor graphics/media services and permissive SELinux boot argument. Those are investigation leads, not verified support for the 2024 AFTSS on PS7718/5828. The vendor stack and secure boot/recovery path remain unverified. Embedded Linux would also lose direct Android APK compatibility, so it is a secondary research path.

## Layers

1. **Hardware adaptation:** Sheldon kernel, vendor HALs, boot chain and remote/display/audio drivers. No FireDeck implementation yet.
2. **Android TV platform:** framework, ART, package manager, settings, media and input. Supplied by the development image today.
3. **FireDeck components:** Home APK in `tv/app/`, future system utilities, product integration in `os/product/`. Home is deliberately unprivileged.
4. **Development console:** existing FireDeck Desktop, with device-serial scoped ADB for future virtual and physical testing.

Home enumerates launchable applications through `PackageManager`, stores favourites in app-private preferences and delegates system configuration to supported Settings activities. It does not replace platform settings or require a background service. The launcher can be selected as HOME in a development image; installing its APK alone does not create an OS.
