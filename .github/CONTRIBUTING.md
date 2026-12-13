# Contributing

Thanks for helping build FireDeck. Start with an issue that describes the device model, Android/Fire OS version, expected behavior, and a safe way to reproduce the problem. Remove account data, tokens, MAC addresses, private IPs and personal content from logs and screenshots.

Development setup: follow [installation](../docs/getting-started/INSTALLATION.md), run `PYTHONPATH=desktop/src pytest -q desktop/tests`, and use the CI formatting and lint commands. Keep ADB operations serial-scoped and add meaningful tests for parsing, validation and safety boundaries. Do not propose firmware flashing or unlock procedures as app features.

Open a pull request with a short description, test results and screenshots for UI changes. Keep feature claims aligned with working code. By contributing, you agree that your original contribution can be distributed under this repository's MIT License.
