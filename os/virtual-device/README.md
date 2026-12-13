# Virtual development workflow

The standalone APK is the first prototype level: FireDeck components running on an existing Android TV image. `os/product/firedeck_home.mk` is an integration fragment for a future customized system image. No independently compiled OS image exists yet.

## Build the component

Install a JDK 17 or newer, Android command-line tools, Android SDK Platform 35 and Build Tools 35.0.0 outside the repository. The build script defaults to `$HOME/.local/share/firedeck-android-sdk`; set `ANDROID_SDK_ROOT` to override. Ensure `javac` and `keytool` are on `PATH`, then run from the repository root:

```bash
./os/scripts/build-home.sh
```

The resulting `os/build/home/FireDeckHome-debug.apk` is signed with a local development key stored only in ignored `os/build/`. It is for virtual-device development, not release distribution.

## Run on an Android TV virtual device

When a virtual Android TV image and emulator are available, create an AVD using `avdmanager`, start it with `emulator -avd <name>`, and use the emulator serial explicitly:

```bash
adb -s emulator-5554 install -r os/build/home/FireDeckHome-debug.apk
adb -s emulator-5554 shell am start -n org.firedeck.home/.HomeActivity
adb -s emulator-5554 shell input keyevent KEYCODE_DPAD_RIGHT
```

In the launcher, D-pad moves focus, Select opens an app, Menu marks a favourite, Back returns, and Settings opens supported platform panels. Use a TV emulator only; these commands must not target the physical Fire TV serial. The actual virtual-device outcome is recorded in [CHECKPOINT.md](../CHECKPOINT.md).

For AOSP source integration, put this repository at a known path inside the source tree or copy the `tv/app` module into a product source checkout, add `tv/app` to Soong namespaces, and inherit `os/product/firedeck_home.mk`. A complete product requires additional upstream AOSP/LineageOS configuration and platform build resources.
