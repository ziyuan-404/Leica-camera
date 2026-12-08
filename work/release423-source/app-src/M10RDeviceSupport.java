package com.kobbin.leicaflavor;

import android.os.Build;

/** Expose M10R only on a Pandora profile selected by the camera ABI verifier. */
final class M10RDeviceSupport {
    static final String SUPPORTED_DEVICE = "pandora";
    private M10RDeviceSupport() {}

    static boolean supported(String reportedDevice, String physicalDevice,
            String productDevice, String profile) {
        return "nezha".equals(reportedDevice) && SUPPORTED_DEVICE.equals(physicalDevice)
                && SUPPORTED_DEVICE.equals(productDevice)
                && ("pandora-os4050".equals(profile) || "pandora-os4060".equals(profile));
    }

    static boolean detect() {
        try {
            String reported = Build.DEVICE;
            String physical = PhysicalIdentity.actual(reported);
            String product = PhysicalIdentity.nativeGetprop("ro.product.device");
            String profile = StartupProperties.read("sys.leica_camera.profile");
            return supported(reported, physical, product, profile);
        } catch (Throwable unavailable) { return false; }
    }
}
