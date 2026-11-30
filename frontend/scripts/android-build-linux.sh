#!/usr/bin/env bash
set -euo pipefail

# Mantém o cache e os temporários do Gradle no sistema de arquivos Linux.
work="$(mktemp -d)"
cd "$work"
export ANDROID_HOME="$work/sdk"
mkdir -p "$ANDROID_HOME" frontend/node_modules/@capacitor "$HOME/.android"

curl -fsSL --retry 2 https://dl.google.com/android/repository/commandlinetools-linux-15859902_latest.zip -o sdk.zip
echo '4e4c464f145a7512b57d088ac6c278c03c9eea610886b35a5e0804e74eedf583  sdk.zip' | sha256sum -c -
(cd "$ANDROID_HOME" && jar xf ../sdk.zip)
cp -r /licenses "$ANDROID_HOME/licenses"
chmod +x "$ANDROID_HOME"/cmdline-tools/bin/*
"$ANDROID_HOME/cmdline-tools/bin/sdkmanager" --sdk_root="$ANDROID_HOME" 'platforms;android-36' 'build-tools;35.0.0'

tar -C /src --exclude=build --exclude=.gradle --exclude=local.properties -cf - android | tar -C frontend -xf -
cp -r /src/node_modules/@capacitor/android frontend/node_modules/@capacitor/
if [ -f /out/debug.keystore ]; then
  cp /out/debug.keystore "$HOME/.android/debug.keystore"
fi

cd frontend/android
sed -i 's/\r$//' gradlew
bash ./gradlew --no-daemon --max-workers=2 assembleDebug
artifact="Iron-Book-debug.apk"
if [ -n "${IRON_BOOK_BETA_ORIGIN:-}" ]; then
  artifact="Iron-Book-beta-debug.apk"
fi
cp app/build/outputs/apk/debug/app-debug.apk "/out/$artifact"
cp "$HOME/.android/debug.keystore" /out/debug.keystore
