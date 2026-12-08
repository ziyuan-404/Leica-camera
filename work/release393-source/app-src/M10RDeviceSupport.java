package com.kobbin.leicaflavor;

import android.os.Build;

/** Exact product/firmware tuples admitted for this four-device compatibility candidate.
 * Runtime capture and image output are not verified by this admission list.
 */
final class M10RDeviceSupport {
    static final String REPORTED_DEVICE = "nezha";
    private static final String[][] EXACT_PRODUCT_FIRMWARES = {
            {"pandora", "OS4.0.5.0.XBLCNXM"},
            {"pandora", "OS4.0.6.0.XBLCNXM"},
            {"myron", "OS4.0.6.0.XPMCNXM"},
            {"popsicle", "OS4.0.6.0.XPBCNXM"},
            {"pudding", "OS4.0.5.0.XPCCNXM"},
            {"pudding", "OS4.0.6.0.XPCCNXM"}
    };
    private M10RDeviceSupport() {}

    static boolean supported(String reportedDevice, String physicalDevice,
            String productDevice, String incremental) {
        if (!REPORTED_DEVICE.equals(reportedDevice) || physicalDevice == null
                || !physicalDevice.equals(productDevice)) return false;
        for (String[] profile : EXACT_PRODUCT_FIRMWARES) {
            if (profile[0].equals(physicalDevice) && profile[1].equals(incremental)) return true;
        }
        return false;
    }

    static boolean detect() {
        try {
            String reported = Build.DEVICE;
            String physical = PhysicalIdentity.actual(reported);
            String product = PhysicalIdentity.nativeGetprop("ro.product.device");
            String incremental = PhysicalIdentity.nativeGetprop("ro.build.version.incremental");
            return supported(reported, physical, product, incremental);
        } catch (Throwable unavailable) { return false; }
    }
}
