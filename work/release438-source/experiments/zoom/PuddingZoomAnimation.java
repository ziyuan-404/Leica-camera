package com.kobbin.leicaflavor;

import android.animation.ValueAnimator;
import android.util.Log;
import com.kobbin.leicaflavor.compat.XC_MethodHook;
import com.kobbin.leicaflavor.compat.XposedBridge;
import com.kobbin.leicaflavor.compat.XposedHelpers;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

/** Tuning for the original 6.6 rear zoom button path on Pudding OS4.0.6.0. */
final class PuddingZoomAnimation {
    private static final String TAG = "LeicaZoomAnimation";
    private static final int PHOTO = 163;
    private static final int PRO = 167;
    private static final long PHOTO_MAX_MS = 200;
    private static final long PRO_MS = 100;
    private static boolean installed;
    private static int reports;

    static synchronized void install(ClassLoader loader, String device) {
        if (!"pudding".equals(device) || installed) return;
        List<XC_MethodHook.Unhook> hooks = new ArrayList<>();
        try {
            Class<?> properties = XposedHelpers.findClass("android.os.SystemProperties", null);
            Object firmware = XposedHelpers.callStaticMethod(properties, "get", "ro.build.version.incremental", "");
            if (!"OS4.0.6.0.XPCCNXM".equals(firmware)) return;
            if ("0".equals(XposedHelpers.callStaticMethod(properties, "get", "debug.leica.zoom_animation", "1"))) return;

            Class<?> menu = XposedHelpers.findClass("H4.Z", loader);
            Class<?> zoom = XposedHelpers.findClass("ur.i", loader);
            Class<?> config = XposedHelpers.findClass("com.android.camera.data.data.i", loader);
            Class<?> listener = XposedHelpers.findClass("H4.Z$b", loader);
            Class<?> data = XposedHelpers.findClass("g2.a", loader);
            Method rearData = data.getDeclaredMethod("g");
            Method cameraFacing = rearData.getReturnType().getDeclaredMethod("C");
            Method click = menu.getDeclaredMethod("jr", int.class, int.class);
            Method photoRamp = zoom.getDeclaredMethod("m", float.class, float.class);
            Method proRamp = menu.getDeclaredMethod("sr", float.class, float.class);
            Method proSat = config.getDeclaredMethod("j1", int.class, boolean.class);
            Constructor<?> proListener = listener.getDeclaredConstructor(menu, float.class, boolean.class, boolean.class);
            Field proAnimator = menu.getDeclaredField("m");
            Method teleBoundary = zoom.getDeclaredMethod("h");
            Method standaloneBoundary = zoom.getDeclaredMethod("i");
            if (photoRamp.getReturnType() != ValueAnimator.class || proAnimator.getType() != ValueAnimator.class
                    || cameraFacing.getReturnType() != int.class || proSat.getReturnType() != boolean.class
                    || teleBoundary.getReturnType() != float.class || standaloneBoundary.getReturnType() != float.class) {
                throw new IllegalStateException("Unexpected 6.6 zoom API");
            }

            ThreadLocal<Click> activeClick = new ThreadLocal<>();
            ThreadLocal<Click> activeProRamp = new ThreadLocal<>();
            hooks.add(XposedBridge.hookMethod(click, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) throws ReflectiveOperationException {
                    p.setObjectExtra("previousZoomClick", activeClick.get());
                    activeClick.remove();
                    int mode = XposedHelpers.getIntField(p.thisObject, "mCurrentMode");
                    if ((mode == PHOTO || mode == PRO) && (int) cameraFacing.invoke(rearData.invoke(null)) == 0) {
                        activeClick.set(new Click(p.thisObject, mode));
                    }
                }

                @Override protected void afterHookedMethod(MethodHookParam p) {
                    restore(activeClick, p.getObjectExtra("previousZoomClick"));
                }
            }));

            // The stock process animator already supplies the nonlinear zoom curve and camera requests.
            hooks.add(XposedBridge.hookMethod(photoRamp, new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) throws ReflectiveOperationException {
                    Click tap = activeClick.get();
                    if (tap == null || tap.mode != PHOTO || !(p.getResult() instanceof ValueAnimator)) return;
                    float from = (Float) p.args[0];
                    float to = (Float) p.args[1];
                    if (!validRange(from, to)) return;
                    float tele = (float) teleBoundary.invoke(null);
                    float standalone = (float) standaloneBoundary.invoke(null);
                    ValueAnimator animator = (ValueAnimator) p.getResult();
                    long duration = animator.getDuration();
                    if (sameLensBand(from, to, tele, standalone) || duration <= PHOTO_MAX_MS) return;
                    animator.setDuration(PHOTO_MAX_MS);
                    report("photo", from, to, duration, PHOTO_MAX_MS);
                }
            }));

            // Apply the upstream duration and interpolation changes only to the stock Pro animator.
            hooks.add(XposedBridge.hookMethod(proRamp, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) throws ReflectiveOperationException {
                    p.setObjectExtra("previousProZoomRamp", activeProRamp.get());
                    activeProRamp.remove();
                    Click tap = activeClick.get();
                    if (tap == null || tap.mode != PRO || tap.menu != p.thisObject) return;
                    float from = (Float) p.args[0];
                    float to = (Float) p.args[1];
                    if (!validRange(from, to)) return;
                    float tele = (float) teleBoundary.invoke(null);
                    float standalone = (float) standaloneBoundary.invoke(null);
                    // Across a lens boundary, the original client must already have SAT enabled.
                    if (sameLensBand(from, to, tele, standalone) || (boolean) proSat.invoke(null, PRO, false)) {
                        activeProRamp.set(tap);
                    }
                }

                @Override protected void afterHookedMethod(MethodHookParam p) {
                    restore(activeProRamp, p.getObjectExtra("previousProZoomRamp"));
                }
            }));
            hooks.add(XposedBridge.hookMethod(proListener, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) throws IllegalAccessException {
                    Click tap = activeProRamp.get();
                    if (tap == null || p.args[0] != tap.menu || (boolean) p.args[3]) return;
                    ValueAnimator animator = (ValueAnimator) proAnimator.get(tap.menu);
                    if (animator == null || animator.getDuration() != 0) return;
                    animator.setDuration(PRO_MS);
                    p.args[2] = true;
                    if (reports++ < 20) Log.i(TAG, "pro native ramp 0->" + PRO_MS + "ms target=" + p.args[1]);
                }
            }));
            installed = true;
            Log.i(TAG, "Ready for Pudding 6.6 rear lens buttons");
        } catch (Throwable error) {
            for (XC_MethodHook.Unhook hook : hooks) hook.unhook();
            Log.w(TAG, "Zoom animation hooks unavailable", error);
        }
    }

    private static void restore(ThreadLocal<Click> scope, Object previous) {
        if (previous == null) scope.remove();
        else scope.set((Click) previous);
    }

    static boolean validRange(float from, float to) {
        return from >= 0.6f && from <= 10f && to >= 0.6f && to <= 10f && Math.abs(from - to) > 0.01f;
    }

    static boolean sameLensBand(float from, float to, float tele, float standalone) {
        return !crosses(from, to, 1f) && !crosses(from, to, tele) && !crosses(from, to, standalone);
    }

    private static boolean crosses(float from, float to, float threshold) {
        return Float.isFinite(threshold) && threshold > 0f && (from < threshold) != (to < threshold);
    }

    private static void report(String mode, float from, float to, long before, long after) {
        if (reports++ < 20) Log.i(TAG, mode + " native ramp " + from + "->" + to + " " + before + "->" + after + "ms");
    }

    private static final class Click {
        final Object menu;
        final int mode;

        Click(Object menu, int mode) {
            this.menu = menu;
            this.mode = mode;
        }
    }
}
