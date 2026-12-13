#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
sdk_root="${ANDROID_SDK_ROOT:-$HOME/.local/share/firedeck-android-sdk}"
tools="$sdk_root/build-tools/35.0.0"
platform="$sdk_root/platforms/android-35/android.jar"
output="${FIREDECK_BUILD_DIR:-$repo_root/os/build/home}"
src="$repo_root/tv/app/src/main"
for needed in "$tools/aapt2" "$tools/d8" "$tools/apksigner" "$platform"; do
  if [[ ! -e "$needed" ]]; then echo "Missing Android SDK component: $needed" >&2; exit 1; fi
done
mkdir -p "$output/classes" "$output/dex"
"$tools/aapt2" link --manifest "$src/AndroidManifest.xml" -I "$platform" \
  --min-sdk-version 28 --target-sdk-version 30 -o "$output/unsigned.apk"
sources=()
while IFS= read -r source; do sources+=("$source"); done < <(find "$src/java" -name '*.java' -print)
javac -source 8 -target 8 -classpath "$platform" -d "$output/classes" "${sources[@]}"
classes=()
while IFS= read -r class; do classes+=("$class"); done < <(find "$output/classes" -name '*.class' -print)
"$tools/d8" --min-api 28 --lib "$platform" --output "$output/dex" "${classes[@]}"
cp "$output/unsigned.apk" "$output/un-aligned.apk"
(cd "$output/dex" && zip -q "$output/un-aligned.apk" classes.dex)
"$tools/zipalign" -f 4 "$output/un-aligned.apk" "$output/aligned.apk"
key="$output/dev.keystore"
if [[ ! -e "$key" ]]; then
  keytool -genkeypair -keystore "$key" -storepass firedeckdev -keypass firedeckdev \
    -alias development -keyalg RSA -keysize 2048 -validity 3650 \
    -dname 'CN=FireDeck development only' -noprompt >/dev/null 2>&1
  chmod 600 "$key"
fi
"$tools/apksigner" sign --ks "$key" --ks-key-alias development \
  --ks-pass pass:firedeckdev --key-pass pass:firedeckdev \
  --out "$output/FireDeckHome-debug.apk" "$output/aligned.apk"
"$tools/apksigner" verify --verbose "$output/FireDeckHome-debug.apk"
echo "Built $output/FireDeckHome-debug.apk"
