# Firmware analysis · initial pass

The connected device fingerprint is `Amazon/sheldon/sheldon:9/PS7718.5828N/[redacted-build-id]:user/amz-p,release-keys` (trailing build identifier masked for public release). It reports bootloader lock `1` and Verified Boot `green`. The kernel build date is 2026-11-16. [Amazon's Fire OS 7 guide](https://developer.amazon.com/docs/fire-tv/fire-os-7) identifies Android 9/API 28 as its base. The observed lock state is consistent with [Android Verified Boot state documentation](https://source.android.com/docs/security/features/verifiedboot/device-state): locked devices verify signed software.

No firmware was downloaded, flashed, downgraded or modified. Signing keys, rollback indexes and recovery compatibility have not been verified.
