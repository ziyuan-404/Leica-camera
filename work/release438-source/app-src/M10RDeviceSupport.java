package com.kobbin.leicaflavor;

import android.os.Build;

/** Bind the selector to the matched camera ABI and its active provider. */
final class M10RDeviceSupport {
    private static final java.util.regex.Pattern READY = java.util.regex.Pattern.compile("ready:[1-9][0-9]*");
    private static volatile String activeProfile;
    private M10RDeviceSupport() {}

    static boolean supported(String reportedDevice, String physicalDevice,
            String productDevice, String profile) {
        if (!"nezha".equals(reportedDevice) || physicalDevice == null
                || !physicalDevice.equals(productDevice)) return false;
        switch (physicalDevice) {
            case "pandora": case "pudding": case "popsicle": case "myron":
                return (physicalDevice + "-os4050").equals(profile)
                        || (physicalDevice + "-os4060").equals(profile)
                        || (("popsicle".equals(physicalDevice) || "pandora".equals(physicalDevice))
                            && (physicalDevice + "-os4080").equals(profile));
            default: return false;
        }
    }

    static boolean bridgeReady(String profile, String runtime, String bridge) {
        return profile != null && runtime != null && READY.matcher(runtime).matches()
                && (profile + runtime.substring("ready".length())).equals(bridge);
    }

    static boolean ready() {
        String profile = activeProfile;
        if (profile == null) return false;
        if (profile.startsWith("pandora-")) return true;
        try {
            return bridgeReady(profile, StartupProperties.read("sys.leica_camera.runtime"),
                    StartupProperties.read("sys.leica_camera.m10r_ready"));
        } catch (Throwable unavailable) { return false; }
    }

    static boolean detect() {
        try {
            String reported = Build.DEVICE;
            String physical = PhysicalIdentity.actual(reported);
            String product = PhysicalIdentity.nativeGetprop("ro.product.device");
            String profile = StartupProperties.read("sys.leica_camera.profile");
            activeProfile = supported(reported, physical, product, profile) ? profile : null;
        } catch (Throwable unavailable) { activeProfile = null; }
        return activeProfile != null;
    }
}
