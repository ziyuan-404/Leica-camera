package com.kobbin.leicaflavor;

/** Small, data-only gates for the Legend portrait adapter. */
final class LegendBokehRoutePolicy {
    private LegendBokehRoutePolicy() {}

    static int portraitRearMode(boolean rear, boolean nativeDualId, boolean supportsDual,
            boolean simpleMode, boolean supportsSingle) {
        if (!rear) return -1;
        if (nativeDualId || supportsDual) return 0x9000;
        if (simpleMode || supportsSingle) return 0x9003;
        return -1;
    }

    static int nativePresetIndex(float requested, float[] starts) {
        if (!positiveFinite(requested) || starts == null) return -1;
        int match = -1;
        for (int i = 0; i < starts.length; i++) {
            if (!positiveFinite(starts[i])) return -1;
            if (Math.abs(requested - starts[i]) <= 0.0001f * Math.max(requested, starts[i])) {
                if (match >= 0) return -1;
                match = i;
            }
        }
        return match;
    }

    static boolean accepts(float zoom, float start, float end, float aperture, float[] supported) {
        if (!positiveFinite(zoom) || !positiveFinite(start) || !positiveFinite(end)
                || !positiveFinite(aperture) || end < start || zoom < start || zoom > end
                || supported == null || supported.length == 0) {
            return false;
        }
        boolean found = false;
        for (float candidate : supported) {
            if (!positiveFinite(candidate)) return false;
            if (candidate == aperture) found = true;
        }
        return found;
    }

    static int style(String name) {
        if ("M9".equals(name)) return 1;
        if ("M3".equals(name)) return 2;
        if ("M10R".equals(name)) return 3;
        return 0;
    }

    static boolean mayCapture(boolean requested, boolean exactOwner, boolean prepared,
            boolean sameSetting) {
        return !requested || (exactOwner && prepared && sameSetting);
    }

    static boolean validRequestLengths(int streamBytes, int requestBytes) {
        return streamBytes >= 20 && requestBytes >= 56
                && streamBytes <= 1024 * 1024 && requestBytes <= 1024 * 1024;
    }

    private static boolean positiveFinite(float value) {
        return !Float.isNaN(value) && !Float.isInfinite(value) && value > 0.0f;
    }
}
