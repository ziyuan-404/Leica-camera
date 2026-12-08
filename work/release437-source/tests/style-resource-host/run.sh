#!/bin/bash
set -euo pipefail
host=$(cd "$(dirname "$0")" && pwd)
src="$host/../app-src"
base="$host/../../enhancement-color432-20261113/candidate-432/module/Leica-camera-0.432-build432.apk"
fixture=$(mktemp -d "${TMPDIR:-/tmp}/style-resource433.XXXXXXXX")
trap 'rm -rf "$fixture"' EXIT
cp "$base" "$fixture/module.apk"
jdk=${STYLE_TEST_JDK:-/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home}
find "$host" -name '*.java' -print0 | xargs -0 "$jdk/bin/javac" -encoding UTF-8 -d "$fixture/classes" \
  "$src/M10RResourceArchiveBootstrap.java" "$src/M10RResourceCarrier.java" \
  "$src/M10RPickerOpenRequests.java" "$src/BottomControlResourcesContract.java" "$src/R.java"
"$jdk/bin/java" -cp "$fixture/classes" com.kobbin.leicaflavor.StyleResourceTestLauncher \
  "$fixture" "$src/assets/m10r-legendary/r4-bottom-resource-container.zip"
