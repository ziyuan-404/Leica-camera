package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Intent;
import android.os.Build;

/** The signed 17 Max camera keeps its stock provider and uses the existing photo palette hooks. */
final class ByronStockCamera {
    static final String APK_SHA = "a4177bd7bbb2bf57730d6911838fb8332ee5bec6d042e8671a6202378285eded";
    private static final String PROFILE = "byron-os4050";

    static boolean active() {
        try {
            return PROFILE.equals(StartupProperties.read("sys.leica_camera.stock_backend"));
        } catch (Exception unavailable) {
            return false;
        }
    }

    static boolean isDevice() {
        return "byron".equals(Build.DEVICE) || active();
    }

    static boolean install(String cameraDigest, ClassLoader loader) {
        if (!APK_SHA.equals(cameraDigest)) return isDevice();
        if (active()) PalettePrototypeHooks.installCamera(loader);
        return true;
    }

    static boolean open(Activity launcher) {
        if (!isDevice()) return false;
        try {
            Intent camera = new Intent(Intent.ACTION_MAIN).setClassName(
                    LeicaFlavor.PACKAGE, "com.android.camera.Camera");
            launcher.startActivity(camera);
            launcher.finish();
            return true;
        } catch (RuntimeException unavailable) {
            LeicaFlavor.log("BYRON_STOCK_LAUNCH_UNAVAILABLE " + unavailable.getClass().getSimpleName());
            return false;
        }
    }
}
