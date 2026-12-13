# Compatibility matrix

| Evidence item | 2022 Sheldon port | Connected AFTSS |
|---|---|---|
| Codename | sheldon in release title | sheldon from ADB |
| Release era | 2022 | 2024 product, 2026 firmware |
| API / ROM | LineageOS 18.1 (Android 11) | Fire OS 7 / Android 9 |
| Exact board revision match | Not established | Not established |
| PS7718/5828 support | Not documented in inspected release | Installed |
| Verified boot / recovery method | Historical community method | Locked / green; safe method unverified |
| Installation evidence on this unit | None | None |

Sources: [release page](https://github.com/mt8695/android_device_amazon_sheldon/releases), [Amazon model table](https://developer.amazon.com/docs/device-specs/identify-fire-tv-devices.html), local read-only ADB inventory. Result: **not compatible for installation on current evidence**. This is an evidence status, not proof of inherent impossibility.

## Component-level adaptation evidence · 2026-12-13

| Component | Existing Fire OS | Historical LineageOS | Source availability | Current FireDeck OS | Evidence and blocker |
|---|---|---|---|---|---|
| Boot and recovery | Working locked, green Verified Boot | Historical 2022 image released | [Sheldon BoardConfig](https://github.com/mt8695/android_device_amazon_sheldon/blob/lineage-18.1/BoardConfig.mk) | No image or install path | Current firmware signing and recovery compatibility unverified |
| Kernel | 4.4.162+ observed | `sheldon_defconfig` and `kernel/amazon/mt8695` required | Historical [device tree](https://github.com/mt8695/android_device_amazon_sheldon/tree/lineage-18.1) names dependency | No kernel build | Exact current kernel source tag and board revision unknown |
| Graphics and HDMI | Working on Fire OS | Historical graphics HAL declarations | Device tree references vendor services; full redistributable stack unverified | Emulator uses virtual graphics | MT8695D HAL/kernel/firmware matching unverified |
| Wi-Fi and Bluetooth | Working on Fire OS | Historical release reports both working | Historical vendor dependency; reuse rights and current compatibility unverified | Emulator platform only | Current radio firmware and HAL matching unverified |
| Audio and media decode | Working on Fire OS | Historical release reports hardware decode/audio | Historical vendor components needed | Emulator platform only | Native decoder/audio HAL provenance and current compatibility unverified |
| HDMI-CEC and remote | Remote works on Fire OS | Historical release reports CEC and remote support | Device configuration and key layouts exist historically | D-pad interface implemented; emulator test pending | Input mapping on AFTSS revision unverified |
| Android application runtime | Fire OS 7 / API 28 works | LineageOS 18.1 / Android 11 | AOSP and LineageOS source available | Portable FireDeck Home source | Full customized system image unbuilt |

The historical tree's [product definition](https://github.com/mt8695/android_device_amazon_sheldon/blob/lineage-18.1/lineage_sheldon.mk) inherits an AOSP TV base and LineageOS TV configuration, but its build fingerprint points to older Fire OS 7.0. This matrix records evidence for further source work, not a compatibility claim for the physical AFTSS.
