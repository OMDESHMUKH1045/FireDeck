# Bootloader status

The device reports `ro.boot.flash.locked=1` and `ro.boot.verifiedbootstate=green`. The [AOSP device-state documentation](https://source.android.com/docs/security/features/verifiedboot/device-state) explains that locked bootloaders enforce a signed boot chain. No supported unlock or recovery procedure has been validated for this exact AFTSS hardware and PS7718/5828 firmware.

No flashing, partition writes, exploits, downgrade, Verified Boot changes or bootloader commands are authorized in this project phase. A future proposal needs independent hardware identification, a documented reversible recovery path, firmware compatibility evidence, and explicit separate review.
