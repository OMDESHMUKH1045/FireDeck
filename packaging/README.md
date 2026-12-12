# Packaging

The `desktop/` Python project builds a source distribution and wheel with its MIT license, README and app icon. `.github/workflows/release.yml` runs a package check and uploads the built files as a workflow artifact for a tag or manual run; it does not publish a release automatically. A native RPM/AppImage and desktop entry are later work.
