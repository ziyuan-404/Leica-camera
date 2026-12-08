#!/bin/sh
set -eu
ROOT=/Volumes/d/18pm_camera
TASK="$ROOT/work/provideo-zoom-candidate-20261114"
JDK=/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home
SDK=/Users/kobbin/.local/android-sdk/platforms/android-34/android.jar
CLASSES="$ROOT/work/tele-color436-20261114/build-output-436/436/classes"
API="$ROOT/work/18pro-to-17pro-ksu/runtime/lsposed/xposed-api-82.jar"
MODERN="$ROOT/work/release231-20261018/api102/api-102.0.0-classes.jar"
OUT=$(mktemp -d "${TMPDIR:-/tmp}/leica-pro-video-test.XXXXXXXX")
trap 'rm -rf "$OUT"' EXIT
"$JDK/bin/javac" -encoding UTF-8 --release 8 -proc:none -cp "$CLASSES:$SDK:$API:$MODERN" -d "$OUT" "$TASK/LeicaFlavor.java" "$TASK/test/android/util/SparseArray.java" "$TASK/test/com/kobbin/leicaflavor/M9NeutralPostprocess.java" "$TASK/test/com/kobbin/leicaflavor/ProVideoZoomTest.java"
"$JDK/bin/java" -cp "$OUT:$CLASSES:$SDK:$API:$MODERN" com.kobbin.leicaflavor.ProVideoZoomTest

"$JDK/bin/javac" -encoding UTF-8 --release 8 -proc:none -cp "$OUT:$CLASSES:$SDK:$API:$MODERN" -d "$OUT" "$TASK/test/de/robv/android/xposed/XC_MethodHook.java" "$TASK/test/de/robv/android/xposed/XposedHelpers.java" "$TASK/test/android/util/Log.java" "$TASK/test/g2/a.java" "$TASK/test/com/kobbin/leicaflavor/ProVideoHookTest.java"
"$JDK/bin/java" -cp "$OUT:$CLASSES:$SDK:$API:$MODERN" com.kobbin.leicaflavor.ProVideoHookTest
