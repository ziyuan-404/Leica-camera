#!/usr/bin/env python3
"""Run actual 432 estimator and postprocess Java using host Android/Editor mocks."""
from pathlib import Path
import argparse
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--candidate", type=Path, default=HERE.parent / "app-src")
parser.add_argument("--tele-routing", action="store_true")
args = parser.parse_args()
APP = args.candidate
GRAPHICS = HERE.parents[1] / "enhancement-color432-20261113/host-replay/android/graphics"
JDK = Path("/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home/bin")

MOCKS = {
    "android/app/Application": """
        public class Application {
            public Application getContentResolver() { return this; }
            public java.io.InputStream openInputStream(android.net.Uri uri) {
                return new java.io.ByteArrayInputStream(new byte[]{1});
            }
        }""",
    "android/app/ActivityThread": """
        public class ActivityThread {
            public static Application currentApplication() { return new Application(); }
        }""",
    "android/graphics/BitmapFactory": """
        public class BitmapFactory {
            public static class Options {
                public int inSampleSize;
                public Bitmap.Config inPreferredConfig;
            }
            public static Bitmap decodeStream(java.io.InputStream input, Object padding, Options options) {
                int n = com.kobbin.leicaflavor.TestInputs.sourceSize();
                return new Bitmap(n, n, com.kobbin.leicaflavor.TestInputs.sourceColor, com.kobbin.leicaflavor.TestInputs.source());
            }
        }""",
    "android/net/Uri": """
        public class Uri {
            public String getScheme() { return "content"; }
        }""",
    "android/os/Build": """
        public class Build {
            public static String DEVICE;
            public static class VERSION { public static String INCREMENTAL = "MOCK"; }
        }""",
    "android/os/Looper": """
        public class Looper {
            public static Looper myLooper() { return new Looper(); }
            public static Looper getMainLooper() { return new Looper(); }
        }""",
    "android/os/SystemClock": "public class SystemClock {}",
    "de/robv/android/xposed/XC_MethodHook": """
        public class XC_MethodHook {
            public static final class MethodHookParam {
                public final Object thisObject;
                private Object result;
                public MethodHookParam(Object owner, Object value) { thisObject = owner; result = value; }
                public boolean hasThrowable() { return false; }
                public Object getResult() { return result; }
                public void setResult(Object value) { result = value; }
            }
            protected void afterHookedMethod(MethodHookParam param) {}
            public void run(MethodHookParam param) { afterHookedMethod(param); }
        }""",
    "de/robv/android/xposed/XposedBridge": """
        public class XposedBridge {
            public static XC_MethodHook hook;
            public static void hookMethod(java.lang.reflect.Method method, XC_MethodHook callback) {
                hook = callback;
            }
        }""",
    "de/robv/android/xposed/callbacks/XC_LoadPackage": """
        public class XC_LoadPackage {
            public static class LoadPackageParam {
                public String packageName = "com.miui.mediaeditor";
                public String processName = packageName;
                public final ClassLoader classLoader = getClass().getClassLoader();
                public final AppInfo appInfo = new AppInfo();
            }
            public static class AppInfo { public final String sourceDir = "/mock/editor.apk"; }
        }""",
    "tv/g": "public class g { public static class a {} }",
    "tv/b": """
        public class b {
            public final android.net.Uri b = new android.net.Uri();
            public final b30.g e;
            protected b(String type, int sensor) { e = type == null ? null : new b30.g(type, sensor); }
            public Object r(android.graphics.Bitmap input, g.a completion) { return input; }
        }""",
    **{
        "tv/" + name: f"public final class {name} extends b {{ public {name}(String type, int sensor) {{ super(type, sensor); }} }}"
        for name in ("u", "l", "v")
    },
    "b30/g": """
        public final class g {
            public final String e;
            public final h k;
            public g(String type, int sensor) { e = type; k = new h(sensor); }
        }""",
    "b30/h": """
        public final class h {
            public final int b = 1;
            public final int sensor;
            public h(int value) { sensor = value; }
        }""",
    "sv/l": """
        public final class l {
            public static byte[] b(android.net.Uri uri, b30.h meta) { return new byte[]{(byte) meta.sensor}; }
        }""",
    "com/miui/mediaeditor/legendary/meta/LegendMetaProto": """
        public class LegendMetaProto {
            public static final class M9Msg {
                private final int sensor;
                private M9Msg(int type) { sensor = type; }
                public static M9Msg parseFrom(byte[] bytes) { return new M9Msg(bytes[0]); }
                public M9Msg getAispAwbgain() { return this; }
                public float getRgain() { return com.kobbin.leicaflavor.TestInputs.awbRed; }
                public float getGgain() { return 1.0f; }
                public float getBgain() { return com.kobbin.leicaflavor.TestInputs.awbBlue; }
                public int getAispSensortype() { return sensor; }
                public int getAispRawWidth() { return 4032; }
                public int getAispRawHeight() { return 3024; }
                public String getAispAlgoversion() { return "mock alternate version"; }
                public int getAispIso() { return 200; }
                public int getAispLuxIndex() { return 400; }
                public float getAispCct() { return 4432; }
                public int getAispIndoorFlag() { return 1; }
                public int getAispFacerectCount() { return 0; }
            }
        }""",
    "com/kobbin/leicaflavor/PhysicalIdentity": """
        final class PhysicalIdentity { static String actual(String value) { return value; } }""",
    "com/kobbin/leicaflavor/StartupProperties": """
        final class StartupProperties {
            static String profile;
            static String read(String key) { return profile; }
        }""",
    "com/kobbin/leicaflavor/LeicaFlavor": """
        final class LeicaFlavor {
            static String sha = "92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07";
            static String sha256(String ignored) { return sha; }
            static void log(String ignored) {}
        }""",
    "com/kobbin/leicaflavor/TestInputs": """
        public final class TestInputs {
            public static android.graphics.ColorSpace sourceColor = android.graphics.ColorSpace.COMMON_RGB;
            public static float awbRed = 1.56f;
            public static float awbBlue = 1.76f;
            public static int sourceSize() { return GuardCheck.SIZE; }
            public static byte[] source() { return GuardCheck.source.clone(); }
        }""",
}

with tempfile.TemporaryDirectory(prefix="leica-432-color-checks-") as temp:
    root = Path(temp)
    sources = [HERE / "GuardCheck.java", APP / "M9NeutralPostprocess.java"]
    correction = APP / "M9NeutralCorrection.java"
    if args.tele_routing:
        text = correction.read_text()
        header = "public final class M9NeutralCorrection {"
        method = "    static void estimateTeleResidual(Bitmap source, Bitmap result, int sourceHeight, Model model) {"
        assert text.count(header) == 1 and text.count(method) == 1, "candidate tele contract changed"
        text = text.replace(header, header + "\n    static int testTeleCalls = 0;\n    static int testFallbackCalls = 0;")
        text = text.replace(method, method + "\n        testTeleCalls++;")
        fallback = "    static Model emptyMeasuredModel() {"
        assert text.count(fallback) == 1, "candidate fallback contract changed"
        text = text.replace(fallback, fallback + "\n        testFallbackCalls++;")
        correction = root / "M9NeutralCorrection.java"
        correction.write_text(text)
        sources.extend([HERE / "TeleRoutingCheck.java", HERE / "LandscapeCheck.java", HERE / "FallbackCheck.java", HERE / "AlignmentCheck.java", HERE / "ShiftSweep.java"])
    sources.append(correction)
    for name, body in MOCKS.items():
        path = root / (name + ".java")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("package " + name.rsplit("/", 1)[0].replace("/", ".") + ";\n" + body)
        sources.append(path)
    for original in sorted(GRAPHICS.glob("*.java")):
        text = original.read_text()
        if original.name == "ColorSpace.java":
            text = text.replace("    COMMON_RGB;", "    COMMON_RGB, OTHER_RGB, NON_RGB;")
            text = text.replace("public enum Model { RGB }", "public enum Model { RGB, LAB }")
            text = text.replace("return Model.RGB;", "return this == NON_RGB ? Model.LAB : Model.RGB;")
        if original.name == "Bitmap.java":
            text = text.replace("    public boolean isMutable()", """
    public boolean isRecycled() { return false; }
    public Bitmap copy(Config config, boolean mutable) { return new Bitmap(width, height, space, rgba.clone()); }
    public boolean isMutable()""")
        path = root / original.name
        path.write_text(text)
        sources.append(path)
    classes = root / "classes"
    subprocess.run([JDK / "javac", "-d", classes, *sources], check=True)
    subprocess.run([JDK / "java", "-cp", classes, "com.kobbin.leicaflavor.GuardCheck"], check=True)
    if args.tele_routing:
        subprocess.run([JDK / "java", "-cp", classes, "com.kobbin.leicaflavor.TeleRoutingCheck"], check=True)
        subprocess.run([JDK / "java", "-cp", classes, "com.kobbin.leicaflavor.LandscapeCheck"], check=True)
        subprocess.run([JDK / "java", "-cp", classes, "com.kobbin.leicaflavor.FallbackCheck"], check=True)
        subprocess.run([JDK / "java", "-cp", classes, "com.kobbin.leicaflavor.AlignmentCheck"], check=True)
        subprocess.run([JDK / "java", "-cp", classes, "com.kobbin.leicaflavor.ShiftSweep"], check=True)
