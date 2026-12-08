package com.kobbin.leicaflavor;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedHelpers;

/** Front-display menu additions for the exact 6.7.000500.0 camera. */
final class UltraCameraMenu {
    private static final int VIDEO = 162;
    private static final int PHOTO = 163;
    private static final int MOMENT = 256;
    private static final int DOLBY_VISION = 2850;

    static void install(ClassLoader loader) {
        Class<?> layout = XposedHelpers.findClass("L2.c", loader);
        Class<?> data = XposedHelpers.findClass("h2.a", loader);
        Class<?> global = XposedHelpers.findClass("v2.T", loader);
        XposedHelpers.findAndHookMethod("v2.S", loader, "y", global, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (p.hasThrowable() || rearDisplay(layout) || !(p.getResult() instanceof int[])) return;
                if (Boolean.TRUE.equals(XposedHelpers.callMethod(p.args[0], "h", "pref_user_edit_modes", false))) return;
                p.setResult(defaultMomentOrder((int[]) p.getResult()));
            }
        });

        Class<?> dolby = XposedHelpers.findClass("t2.c", loader);
        Class<?> nativeItems = XposedHelpers.findClass("aa.Y4", loader);
        XposedHelpers.findAndHookMethod("q5.Q", loader, "ct", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (p.hasThrowable() || rearDisplay(layout)
                        || XposedHelpers.getIntField(p.thisObject, "mCurrentMode") != VIDEO
                        || !(p.getResult() instanceof List<?>)) return;
                List<?> nativeMenu = (List<?>) p.getResult();
                if (contains(nativeMenu, DOLBY_VISION)) return;
                Object config = XposedHelpers.callStaticMethod(data, "a");
                Object hdr = XposedHelpers.callMethod(config, "x", dolby);
                if (hdr == null || !XposedHelpers.getBooleanField(hdr, "f")) return;
                List<Object> items = new ArrayList<>(nativeMenu);
                items.add(XposedHelpers.callStaticMethod(nativeItems, "D", DOLBY_VISION));
                p.setResult(items);
            }
        });
    }

    static int[] defaultMomentOrder(int[] modes) {
        int photo = -1;
        for (int i = 0; i < modes.length; i++) {
            if (modes[i] == PHOTO) {
                photo = i;
                break;
            }
        }
        if (photo < 0 || (photo + 1 < modes.length && modes[photo + 1] == MOMENT)) return modes;
        int[] ordered = new int[modes.length + 1];
        int next = 0;
        for (int mode : modes) {
            if (mode == MOMENT) continue;
            ordered[next++] = mode;
            if (mode == PHOTO) ordered[next++] = MOMENT;
        }
        return Arrays.copyOf(ordered, next);
    }

    private static boolean rearDisplay(Class<?> layout) {
        return Boolean.TRUE.equals(XposedHelpers.callStaticMethod(layout, "b0"));
    }

    private static boolean contains(List<?> items, int id) {
        for (Object item : items) {
            if (XposedHelpers.getIntField(item, "c") == id) return true;
        }
        return false;
    }
}
