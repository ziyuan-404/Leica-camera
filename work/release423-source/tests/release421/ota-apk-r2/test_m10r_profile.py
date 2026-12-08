"""Exercise the production M10R device/profile check without an Android device."""
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent
JDK_BIN = Path('/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home/bin')

with tempfile.TemporaryDirectory() as temp:
    sandbox = Path(temp)
    (sandbox / 'Build.java').write_text(
        'package android.os; public final class Build { public static String DEVICE; }\n'
    )
    (sandbox / 'Check.java').write_text('''package com.kobbin.leicaflavor;
import android.os.Build;

final class PhysicalIdentity {
    static String actual(String reported) { return "pandora"; }
    static String nativeGetprop(String key) {
        if (!"ro.product.device".equals(key)) throw new AssertionError(key);
        return "pandora";
    }
}

final class StartupProperties {
    static String profile;
    static boolean unavailable;
    static String read(String key) throws java.io.IOException {
        if (!"sys.leica_camera.profile".equals(key)) throw new AssertionError(key);
        if (unavailable) throw new java.io.IOException("test");
        return profile;
    }
}

class Check {
    public static void main(String[] args) {
        String[] devices = {"pandora", "pudding", "popsicle", "myron", "nezha", null};
        String[] profiles = {
            "pandora-os4050", "pandora-os4060", "pandora-os4020", "popsicle-os4050",
            "myron-os4060", "pandora-os4070", "OS4.0.6.0.XBLCNXM", "", null
        };
        for (String physical : devices) for (String product : devices) for (String profile : profiles) {
            boolean expected = "pandora".equals(physical) && "pandora".equals(product)
                    && ("pandora-os4050".equals(profile) || "pandora-os4060".equals(profile));
            if (M10RDeviceSupport.supported("nezha", physical, product, profile) != expected
                    || M10RDeviceSupport.supported("pandora", physical, product, profile)) {
                throw new AssertionError("unexpected M10R device/profile admission");
            }
        }
        Build.DEVICE = "nezha";
        for (String profile : profiles) {
            StartupProperties.profile = profile;
            boolean expected = "pandora-os4050".equals(profile) || "pandora-os4060".equals(profile);
            if (M10RDeviceSupport.detect() != expected) throw new AssertionError("property value");
        }
        StartupProperties.profile = "pandora-os4060";
        StartupProperties.unavailable = true;
        if (M10RDeviceSupport.detect()) throw new AssertionError("missing property must fail closed");
        System.out.println("PASS production M10R device checks and verified-profile handoff");
    }
}
''')
    subprocess.run([
        JDK_BIN / 'javac', '-d', sandbox, sandbox / 'Build.java',
        sandbox / 'Check.java', ROOT / 'app-src/M10RDeviceSupport.java'
    ], check=True)
    subprocess.run([
        JDK_BIN / 'java', '-cp', sandbox, 'com.kobbin.leicaflavor.Check'
    ], check=True)
