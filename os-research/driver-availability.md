# Driver availability · evidence gaps

The current Fire OS image demonstrates functioning display, Wi-Fi, Bluetooth, media decode, audio, HDMI-CEC and remote input on the device, but it does not mean redistributable source or usable vendor HALs exist for a new OS. The [2022 Sheldon LineageOS release](https://github.com/mt8695/android_device_amazon_sheldon/releases) reports working audio, Bluetooth, Wi-Fi, hardware media acceleration, DRM and HDMI-CEC for its historical build; those claims have not been reproduced on AFTSS with current firmware.

Next read-only research: identify exact Amazon kernel release corresponding to PS7718/5828, inspect the historical device tree and vendor extraction notes, compare partition maps from documentation, and determine licenses/availability for graphics and media components.
