package com.kobbin.leicaflavor;

/** Allows blocking only the private OEM selector entry from its own Camera loader. */
final class M10RLegacyPickerPolicy {
    static final String CAMERA_PACKAGE = "com.android.camera";
    static final String LEGACY_ACTIVITY = "com.android.camera.legend.activity.LegendarySelectedActivity";

    private M10RLegacyPickerPolicy() {}

    static boolean shouldBlock(String callerPackage, boolean callerUsesCameraLoader,
            String targetPackage, String targetClass) {
        if (!CAMERA_PACKAGE.equals(callerPackage) || !callerUsesCameraLoader
                || !CAMERA_PACKAGE.equals(targetPackage) || targetClass == null) return false;
        String normalizedClass = targetClass.startsWith(".") ? targetPackage + targetClass : targetClass;
        return LEGACY_ACTIVITY.equals(normalizedClass);
    }
}
