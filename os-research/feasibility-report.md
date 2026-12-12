# FireDeck OS feasibility · preliminary

**Decision, 2026-12-12:** develop on existing Fire OS; keep custom OS work in source analysis and isolated experiments. The connected AFTSS is locked and green Verified Boot. No exact-firmware installation and recovery method has been verified.

A [community Sheldon LineageOS 18.1 release](https://github.com/mt8695/android_device_amazon_sheldon/releases) was last visibly updated in 2022 and provides real historical source and release evidence. [Amazon identifies](https://developer.amazon.com/docs/device-specs/identify-fire-tv-devices.html) the connected AFTSS as a 2024 Fire TV Stick HD running Fire OS 7/API 28. The matching codename does not establish matching board revision, firmware signing, vendor blob compatibility, or a safe recovery path.

The most practical near-term route is a standalone FireDeck TV app on Fire OS, which remains an app rather than a replacement OS. The desktop can use existing ADB. No custom ROM is being installed.

## Research gates before revisiting physical installation

1. Verify exact AFTSS PCB and boot chain revision via read-only evidence.
2. Match kernel source and vendor binaries to the installed firmware.
3. Demonstrate Android TV boot, remote input, graphics, Wi-Fi, audio, decode and sleep/wake in a compatible development environment.
4. Obtain reproducible evidence of install and recovery on the same hardware/firmware, reviewed separately.
