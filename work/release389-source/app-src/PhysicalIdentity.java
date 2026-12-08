package com.kobbin.leicaflavor;

import android.content.Context;
import android.hardware.display.DisplayManager;
import android.view.Display;
import android.util.Log;
import com.kobbin.leicaflavor.compat.XposedHelpers;

/** Separate the module's hardware routing from Device Faker's display identity. */
public final class PhysicalIdentity {
    private static String cached;
    static String nativeGetprop(String name) throws Exception {
        Process process = new ProcessBuilder("/system/bin/getprop", name).start();
        try (java.io.BufferedReader in = new java.io.BufferedReader(
                new java.io.InputStreamReader(process.getInputStream()))) {
            String value = in.readLine();
            return process.waitFor() == 0 ? value : null;
        }
    }

    public static synchronized String actual(String reported) {
        if (!"nezha".equals(reported)) return reported;
        if (cached != null) return cached;
        String actual = null;
        String source = "internal-panel";
        try {
            Class<?> at = XposedHelpers.findClass("android.app.ActivityThread", null);
            Context context = (Context)XposedHelpers.callStaticMethod(at, "currentApplication");
            if (context == null) {
                Object thread = XposedHelpers.callStaticMethod(at, "currentActivityThread");
                context = (Context)XposedHelpers.callMethod(thread, "getSystemContext");
            }
            DisplayManager manager = (DisplayManager)context.getSystemService(Context.DISPLAY_SERVICE);
            for (Display display : manager.getDisplays()) {
                if ((Integer)XposedHelpers.callMethod(display, "getType") != 1 || display.getDisplayId() == 0) continue;
                Display.Mode mode = display.getMode();
                int a = Math.max(mode.getPhysicalWidth(), mode.getPhysicalHeight());
                int b = Math.min(mode.getPhysicalWidth(), mode.getPhysicalHeight());
                if (a == 976 && b == 596) actual = "popsicle";
                else if (a == 904 && b == 572) actual = "pandora";
            }
        } catch (Throwable unavailable) {
            Log.i("LeicaPhysicalIdentity", "PANEL_UNAVAILABLE " + unavailable.getClass().getSimpleName());
        }
        if (actual == null) {
            source = "native-getprop";
            try {
                String value = nativeGetprop("ro.product.device");
                if ("popsicle".equals(value) || "pandora".equals(value)
                        || "pudding".equals(value) || "myron".equals(value)) actual = value;
            } catch (Throwable unavailable) {
                Log.i("LeicaPhysicalIdentity", "PHYSICAL_UNAVAILABLE " + unavailable.getClass().getSimpleName());
            }
        }
        cached = actual == null ? reported : actual;
        Log.i("LeicaPhysicalIdentity", "MODULE_ROUTING reported=" + reported + " physical=" + cached + " source=" + source);
        return cached;
    }
}
