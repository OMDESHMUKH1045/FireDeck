# Hardware analysis · initial pass

**Verified locally:** AFTSS, sheldon board/device, `ro.board.platform=mt8695`, ARMv7 ABI list, 922,268 KiB physical RAM, Android 9 API 28, Linux 4.4.162+. The 2024 [Amazon specification](https://developer.amazon.com/docs/device-specs/device-specifications-fire-tv-streaming-media-player.html) lists MT8695D, quad-core 1.7 GHz, IMG GE8300 and 1 GB RAM. The platform property and commercial SoC name differ in suffix; no board revision dump was obtained.

**Not verified:** exact PCB revision, boot ROM revision, partition layout, compatible kernel source tag, binary HAL provenance, recovery path, and working custom ROM on this exact unit. These need documentary or read-only evidence before any installation planning.
