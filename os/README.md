# FireDeck OS development

FireDeck OS is an experimental Android TV operating-system project. The current deliverable is **a portable native home APK and a product inclusion fragment**, not an independently built OS image or a physically installable Sheldon ROM.

## Documentation

- [Architecture and foundation](architecture.md)
- [Local build and virtual-device workflow](virtual-device/README.md)
- [Development checkpoint](CHECKPOINT.md)
- [Historical Sheldon compatibility research](../os-research/compatibility-matrix.md)

## Components

- [`../tv/app/`](../tv/app/) contains FireDeck Home and basic system settings.
- [`product/firedeck_home.mk`](product/firedeck_home.mk) adds the module to an AOSP-derived TV product.
- [`scripts/build-home.sh`](scripts/build-home.sh) builds a standalone signed development APK with Android SDK tools.

The physical AFTSS remains on its existing firmware. Hardware adaptation, a custom system image, and installation feasibility require separate evidence.
