package com.kobbin.leicaflavor;

import android.animation.ValueAnimator;
import android.util.Log;
import com.kobbin.leicaflavor.compat.XC_MethodHook;
import com.kobbin.leicaflavor.compat.XposedBridge;
import com.kobbin.leicaflavor.compat.XposedHelpers;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

/** Tunes the native 6.7 lens-button animations for the original test and 17 Pro Max profiles. */
final class RearZoomAnimation {
    private static final String TAG = "LeicaZoomAnimation";
    private static final int PHOTO = 163;
    private static final int PRO = 167;
    private static final long PHOTO_MAX_MS = 200;
    private static final long PRO_MS = 100;

    private static final ThreadLocal<Integer> tapMode = new ThreadLocal<>();
    private static final ThreadLocal<Ramp> activeRamp = new ThreadLocal<>();
    private static boolean installed;
    private static int reports;

    static synchronized void install(ClassLoader loader) {
        if (installed) return;
        List<XC_MethodHook.Unhook> hooks = new ArrayList<>();
        try {
            Class<?> properties = XposedHelpers.findClass("android.os.SystemProperties", null);
            // Device Faker can spoof properties read inside the camera process.
            String device = PhysicalIdentity.nativeGetprop("ro.product.odm.device");
            String firmware = PhysicalIdentity.nativeGetprop("ro.build.version.incremental");
            if (!("popsicle".equals(device) && "OS4.0.8.0.XPBCNXM".equals(firmware))
                    && !("pudding".equals(device) && "OS4.0.6.0.XPCCNXM".equals(firmware))) return;
            if ("0".equals(property(properties, "debug.leica.zoom_animation", "1"))) return;

            Class<?> dispatch = XposedHelpers.findClass("Fl.k$a", loader);
            Class<?> viewModel = XposedHelpers.findClass("Fl.k", loader);
            Class<?> indexTap = XposedHelpers.findClass("Il.c", loader);
            Class<?> ratioTap = XposedHelpers.findClass("Il.a$b$b", loader);
            Class<?> model = XposedHelpers.findClass("Al.g", loader);
            Class<?> controller = XposedHelpers.findClass("El.e", loader);
            Class<?> satListener = XposedHelpers.findClass("El.e$a", loader);
            Class<?> nonSatListener = XposedHelpers.findClass("El.d", loader);
            Class<?> completion = XposedHelpers.findClass("Ev.a", loader);
            Class<?> nonSatCompletion = XposedHelpers.findClass("Fl.h", loader);
            Class<?> ratios = XposedHelpers.findClass("Vr.i", loader);

            Field intent = dispatch.getDeclaredField("b");
            Field owner = dispatch.getDeclaredField("c");
            Method mode = viewModel.getDeclaredMethod("y");
            Method front = viewModel.getDeclaredMethod("C");
            Method zoomModel = viewModel.getDeclaredMethod("A");
            Method getController = viewModel.getDeclaredMethod("w");
            Method tele = ratios.getDeclaredMethod("h");
            Method standaloneTele = ratios.getDeclaredMethod("i");
            Field nonSatAnimator = controller.getDeclaredField("c");
            if (owner.getType() != viewModel || getController.getReturnType() != controller
                    || zoomModel.getReturnType() != model || nonSatAnimator.getType() != ValueAnimator.class) {
                throw new IllegalStateException("Unexpected 6.7 zoom animation API");
            }

            hooks.add(XposedBridge.hookMethod(dispatch.getDeclaredMethod("invokeSuspend", Object.class),
                    new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) throws ReflectiveOperationException {
                    p.setObjectExtra("zoomTapMode", tapMode.get());
                    tapMode.remove();
                    Object event = intent.get(p.thisObject);
                    if (!indexTap.isInstance(event) && !ratioTap.isInstance(event)) return;
                    Object vm = owner.get(p.thisObject);
                    int currentMode = (int) mode.invoke(vm);
                    if ((currentMode == PHOTO || currentMode == PRO) && zoomModel.invoke(vm) != null
                            && !(boolean) front.invoke(vm)) tapMode.set(currentMode);
                }

                @Override protected void afterHookedMethod(MethodHookParam p) {
                    restore(tapMode, (Integer) p.getObjectExtra("zoomTapMode"));
                }
            }));

            hooks.add(XposedBridge.hookMethod(viewModel.getDeclaredMethod("I", float.class, float.class),
                    new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) throws ReflectiveOperationException {
                    p.setObjectExtra("zoomRamp", activeRamp.get());
                    activeRamp.remove();
                    Integer currentMode = tapMode.get();
                    if (currentMode == null) return;
                    float from = (float) p.args[0];
                    float to = (float) p.args[1];
                    if (!PuddingZoomAnimation.validRange(from, to)) return;
                    boolean sameBand = PuddingZoomAnimation.sameLensBand(from, to,
                            (float) tele.invoke(null), (float) standaloneTele.invoke(null));
                    ValueAnimator animator = (ValueAnimator) nonSatAnimator.get(getController.invoke(p.thisObject));
                    activeRamp.set(new Ramp(currentMode, from, to, sameBand, animator));
                }

                @Override protected void afterHookedMethod(MethodHookParam p) {
                    restore(activeRamp, (Ramp) p.getObjectExtra("zoomRamp"));
                }
            }));

            // The controller has set up its own curve and requests by the time it creates the listener.
            hooks.add(XposedBridge.hookMethod(satListener.getDeclaredConstructor(float.class, model,
                    float.class, completion, ValueAnimator.class), new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    Ramp ramp = activeRamp.get();
                    if (ramp == null || (float) p.args[0] != ramp.to || (float) p.args[2] != ramp.from) return;
                    ValueAnimator animator = (ValueAnimator) p.args[4];
                    long duration = animator.getDuration();
                    if (ramp.mode == PHOTO && !ramp.sameBand && duration > PHOTO_MAX_MS) {
                        setDuration(animator, ramp, "photo SAT", PHOTO_MAX_MS);
                    } else if (ramp.mode == PRO && duration == 0) {
                        setDuration(animator, ramp, "pro SAT", PRO_MS);
                    } else if (reports++ < 20) {
                        Log.i(TAG, "Native SAT ramp " + ramp.from + "->" + ramp.to + " " + duration + "ms");
                    }
                }
            }));

            hooks.add(XposedBridge.hookMethod(nonSatListener.getDeclaredConstructor(model, float.class,
                    nonSatCompletion), new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    Ramp ramp = activeRamp.get();
                    if (ramp != null && ramp.mode == PRO && ramp.sameBand && (float) p.args[1] == ramp.to
                            && ramp.nonSatAnimator.getDuration() == 0) {
                        setDuration(ramp.nonSatAnimator, ramp, "pro", PRO_MS);
                    }
                }
            }));
            installed = true;
            Log.i(TAG, "Ready for " + device + " 6.7 rear lens buttons");
        } catch (Throwable error) {
            for (XC_MethodHook.Unhook hook : hooks) hook.unhook();
            Log.w(TAG, "Zoom animation hooks unavailable", error);
        }
    }

    private static String property(Class<?> properties, String key, String fallback) {
        return (String) XposedHelpers.callStaticMethod(properties, "get", key, fallback);
    }

    private static <T> void restore(ThreadLocal<T> scope, T previous) {
        if (previous == null) scope.remove();
        else scope.set(previous);
    }

    private static void setDuration(ValueAnimator animator, Ramp ramp, String path, long duration) {
        long previous = animator.getDuration();
        animator.setDuration(duration);
        if (reports++ < 20) {
            Log.i(TAG, path + " " + ramp.from + "->" + ramp.to + " " + previous + "->" + duration + "ms");
        }
    }

    private record Ramp(int mode, float from, float to, boolean sameBand, ValueAnimator nonSatAnimator) {}
}
