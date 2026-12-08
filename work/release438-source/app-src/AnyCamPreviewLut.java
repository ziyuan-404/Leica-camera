package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Context;
import android.graphics.Bitmap;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.SystemClock;
import java.lang.ref.WeakReference;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicInteger;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedHelpers;

/**
 * Feeds dynamically generated 64^3 (512x512 8x8 tiled) 3D LUT bitmaps into the stock camera's
 * GPU preview filter pipeline (RenderEngineV2 / PreviewRenderEngine -> FilterRenderer / CandySDK).
 */
final class AnyCamPreviewLut {
    private static final String LUT_PREFIX = "__anycam_lut__:";
    private static final int LUT_CUBE = 64;
    private static final int LUT_SIZE = 512;
    private static final int ENCODE_TABLE_SIZE = 8192;
    private static final long MIN_INTERVAL_MS = 33L; // ~30 fps throttle during live dragging

    private static final float[] SRGB_TO_LIN = new float[LUT_CUBE];
    private static final byte[] LIN_TO_SRGB = new byte[ENCODE_TABLE_SIZE];

    static {
        for (int i = 0; i < LUT_CUBE; i++) {
            double c = i / (double) (LUT_CUBE - 1);
            SRGB_TO_LIN[i] = (float) (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
        }
        for (int i = 0; i < ENCODE_TABLE_SIZE; i++) {
            double v = i / (double) (ENCODE_TABLE_SIZE - 1);
            double s = v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(v, 1.0 / 2.4) - 0.055;
            LIN_TO_SRGB[i] = (byte) Math.max(0, Math.min(255, (int) Math.round(s * 255.0)));
        }
    }

    private static final Object LOCK = new Object();
    private static final AtomicInteger GENERATION = new AtomicInteger();

    private static volatile boolean installed;
    private static volatile boolean active;
    private static volatile boolean restoring;
    private static Class<?> tuDClass;
    private static Object filterRendererType;
    private static Class<?> effectControllerClass;

    private static Handler worker;
    private static int[] pixelScratch;
    private static boolean scheduled;
    private static long lastPushUptimeMs;
    private static float[] pendingMatrix;
    private static WeakReference<Activity> pendingActivity = new WeakReference<>(null);
    private static float[] appliedMatrix;
    private static String activeKey;
    private static Bitmap activeBitmap;
    private static boolean loggedFailure;
    private static boolean loggedPush;

    private static final Runnable GENERATE_TASK = AnyCamPreviewLut::runGenerate;

    private AnyCamPreviewLut() { }

    static void install(ClassLoader loader) {
        if (installed || loader == null) return;
        try {
            tuDClass = XposedHelpers.findClass("Tu.d", loader);
            filterRendererType = XposedHelpers.getStaticObjectField(tuDClass, "f"); // RENDERER_FILTER (ordinal 5)
            effectControllerClass = XposedHelpers.findClass("com.xiaomi.camera.effect.EffectController", loader);

            XposedHelpers.findAndHookMethod("com.xiaomi.utils.OpenGl3dUtils", loader, "a",
                    Context.class, String.class, boolean.class, boolean.class, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    if (!(p.args[1] instanceof String name) || !name.startsWith(LUT_PREFIX)) return;
                    Bitmap copy = copyActiveBitmap();
                    if (copy != null) {
                        p.setResult(copy);
                    }
                }
            });

            XC_MethodHook guardEffectHook = new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable() || restoring || !active) return;
                    String key;
                    synchronized (LOCK) {
                        key = active ? activeKey : null;
                    }
                    if (key != null) {
                        Object engine = engineFromEffectController(p.thisObject);
                        if (engine != null) pushLutKey(engine, key);
                    }
                }
            };
            XposedHelpers.findAndHookMethod(effectControllerClass, "e0", int.class, int.class, guardEffectHook);
            XposedHelpers.findAndHookMethod(effectControllerClass, "f0", String.class, String.class, guardEffectHook);
            installed = true;
        } catch (RuntimeException | LinkageError error) {
            LeicaFlavor.log("ANYCAM_PREVIEW_LUT_INSTALL_UNAVAILABLE " + error);
        }
    }

    static void apply(Activity activity, float[] lookMatrix, int[] white, boolean forceReapply) {
        if (!installed) {
            if (activity != null) install(activity.getClassLoader());
            if (!installed) return;
        }
        float[] matrix = buildCombinedMatrix(lookMatrix, white);
        String reuseKey = null;
        synchronized (LOCK) {
            active = true;
            if (activity != null) pendingActivity = new WeakReference<>(activity);
            if (activeKey != null && activeBitmap != null && !activeBitmap.isRecycled()
                    && Arrays.equals(appliedMatrix, matrix)) {
                pendingMatrix = null;
                if (forceReapply) reuseKey = activeKey;
                else return;
            } else {
                pendingMatrix = matrix;
                scheduleLocked();
                return;
            }
        }
        if (reuseKey != null) {
            Object engine = resolveEngine(activity);
            if (engine != null) pushLutKey(engine, reuseKey);
        }
    }

    static void clear(Activity activity) {
        boolean wasActive;
        synchronized (LOCK) {
            wasActive = active || activeKey != null || pendingMatrix != null;
            active = false;
            pendingMatrix = null;
            appliedMatrix = null;
            activeKey = null;
            scheduled = false;
            if (worker != null) worker.removeCallbacks(GENERATE_TASK);
            recycleActiveBitmapLocked();
        }
        if (!installed || !wasActive) return;
        restoreStockFilter(activity);
    }

    private static float[] buildCombinedMatrix(float[] look, int[] white) {
        int wx = white != null && white.length > 0 ? white[0] : 0;
        int wy = white != null && white.length > 1 ? white[1] : 0;
        int wz = white != null && white.length > 2 ? white[2] : 0;
        double x = wx / 100.0;
        double y = wy / 100.0;
        double ev = wz * (2.0 / 100.0);
        double exposure = Math.pow(2.0, ev);
        float gR = (float) (exposure * Math.pow(2.0, 0.55 * x - 0.22 * y));
        float gG = (float) (exposure * Math.pow(2.0, 0.45 * y));
        float gB = (float) (exposure * Math.pow(2.0, -0.55 * x - 0.22 * y));
        if (look == null || look.length < 9) {
            return new float[]{
                gR, 0f, 0f,
                0f, gG, 0f,
                0f, 0f, gB
            };
        }
        return new float[]{
            gR * look[0], gR * look[1], gR * look[2],
            gG * look[3], gG * look[4], gG * look[5],
            gB * look[6], gB * look[7], gB * look[8]
        };
    }

    private static void scheduleLocked() {
        if (scheduled) return;
        if (worker == null) {
            HandlerThread thread = new HandlerThread("AnyCamPreviewLut");
            thread.start();
            worker = new Handler(thread.getLooper());
        }
        long elapsed = SystemClock.uptimeMillis() - lastPushUptimeMs;
        long delay = elapsed >= MIN_INTERVAL_MS ? 0L : (MIN_INTERVAL_MS - elapsed);
        scheduled = true;
        if (delay == 0L) worker.post(GENERATE_TASK);
        else worker.postDelayed(GENERATE_TASK, delay);
    }

    private static void runGenerate() {
        float[] matrix;
        Activity activity;
        synchronized (LOCK) {
            scheduled = false;
            if (!active || pendingMatrix == null) return;
            matrix = pendingMatrix;
            pendingMatrix = null;
            activity = pendingActivity.get();
        }

        Bitmap generated;
        try {
            generated = generateLutBitmap(matrix);
        } catch (RuntimeException | OutOfMemoryError error) {
            logOnce("ANYCAM_PREVIEW_LUT_GEN_FAILED " + error);
            return;
        }

        String key = LUT_PREFIX + GENERATION.incrementAndGet();
        synchronized (LOCK) {
            if (!active) {
                generated.recycle();
                return;
            }
            recycleActiveBitmapLocked();
            activeBitmap = generated;
            activeKey = key;
            appliedMatrix = matrix;
            lastPushUptimeMs = SystemClock.uptimeMillis();
            if (pendingMatrix != null) {
                scheduleLocked();
            }
        }

        Object engine = resolveEngine(activity);
        if (engine != null) {
            pushLutKey(engine, key);
        }
    }

    private static Bitmap generateLutBitmap(float[] m) {
        if (pixelScratch == null) {
            pixelScratch = new int[LUT_SIZE * LUT_SIZE];
        }
        int[] pixels = pixelScratch;
        float m00 = m[0], m01 = m[1], m02 = m[2];
        float m10 = m[3], m11 = m[4], m12 = m[5];
        float m20 = m[6], m21 = m[7], m22 = m[8];
        float scale = ENCODE_TABLE_SIZE - 1;

        for (int b = 0; b < LUT_CUBE; b++) {
            int tileX = (b & 7) << 6;
            int tileY = (b >> 3) << 6;
            float linB = SRGB_TO_LIN[b];
            float rb = m02 * linB;
            float gb = m12 * linB;
            float bb = m22 * linB;
            for (int g = 0; g < LUT_CUBE; g++) {
                int rowOffset = ((tileY + g) << 9) + tileX;
                float linG = SRGB_TO_LIN[g];
                float rbg = rb + m01 * linG;
                float gbg = gb + m11 * linG;
                float bbg = bb + m21 * linG;
                for (int r = 0; r < LUT_CUBE; r++) {
                    float linR = SRGB_TO_LIN[r];
                    float lr = rbg + m00 * linR;
                    float lg = gbg + m10 * linR;
                    float lb = bbg + m20 * linR;
                    int outR = lr <= 0f ? 0 : lr >= 1f ? 255 : (LIN_TO_SRGB[(int) (lr * scale + 0.5f)] & 0xFF);
                    int outG = lg <= 0f ? 0 : lg >= 1f ? 255 : (LIN_TO_SRGB[(int) (lg * scale + 0.5f)] & 0xFF);
                    int outB = lb <= 0f ? 0 : lb >= 1f ? 255 : (LIN_TO_SRGB[(int) (lb * scale + 0.5f)] & 0xFF);
                    pixels[rowOffset + r] = 0xFF000000 | (outR << 16) | (outG << 8) | outB;
                }
            }
        }
        return Bitmap.createBitmap(pixels, LUT_SIZE, LUT_SIZE, Bitmap.Config.ARGB_8888);
    }

    private static Bitmap copyActiveBitmap() {
        synchronized (LOCK) {
            if (activeBitmap == null || activeBitmap.isRecycled()) return null;
            try {
                // FilterBasicRender recycles its own mLutBitmap field on swap/detach,
                // so hand it an independent copy while keeping our cached bitmap intact.
                return activeBitmap.copy(Bitmap.Config.ARGB_8888, false);
            } catch (RuntimeException | OutOfMemoryError error) {
                logOnce("ANYCAM_PREVIEW_LUT_COPY_FAILED " + error);
                return null;
            }
        }
    }

    private static void recycleActiveBitmapLocked() {
        if (activeBitmap != null) {
            if (!activeBitmap.isRecycled()) activeBitmap.recycle();
            activeBitmap = null;
        }
    }

    private static void pushLutKey(Object engine, String key) {
        if (engine == null || tuDClass == null || filterRendererType == null) return;
        try {
            invokeExact(engine, "D1", new Class<?>[]{tuDClass}, filterRendererType);
            Object[] attrArgs = new Object[]{
                key,
                Boolean.FALSE, // mNeedDark
                LUT_SIZE,      // mLookupTableSize (512 => 64^3)
                100,           // mEffectDegree (100% strength)
                Boolean.FALSE, // mNeedNoise
                Boolean.FALSE, // mIsLutPath
                Boolean.FALSE, // mNeedSharpen
                new float[0],  // mEffects (empty => stock default non-zero [3],[4] => skips @CvEffect)
                Boolean.FALSE, // mSupportCloud
                0              // mSoftFocusType (none)
            };
            invokeExact(engine, "a1", new Class<?>[]{tuDClass, Object[].class}, filterRendererType, attrArgs);
            invokeExact(engine, "I1", new Class<?>[]{tuDClass, boolean.class}, filterRendererType, Boolean.TRUE);
            if (!loggedPush) {
                loggedPush = true;
                LeicaFlavor.log("ANYCAM_PREVIEW_LUT_PUSHED " + key);
            }
        } catch (RuntimeException | LinkageError error) {
            logOnce("ANYCAM_PREVIEW_LUT_PUSH_FAILED " + error);
        }
    }

    private static void restoreStockFilter(Activity activity) {
        restoring = true;
        try {
            boolean restoredViaController = false;
            if (effectControllerClass != null) {
                Object controller = XposedHelpers.callStaticMethod(effectControllerClass, "u");
                if (controller != null && engineFromEffectController(controller) != null) {
                    int effectId = XposedHelpers.getIntField(controller, "h");
                    int degree = XposedHelpers.getIntField(controller, "v");
                    invokeExact(controller, "e0", new Class<?>[]{int.class, int.class}, effectId, degree);
                    restoredViaController = true;
                }
            }
            if (!restoredViaController) {
                Object engine = resolveEngine(activity);
                if (engine != null && tuDClass != null && filterRendererType != null) {
                    invokeExact(engine, "I1", new Class<?>[]{tuDClass, boolean.class}, filterRendererType, Boolean.FALSE);
                }
            }
        } catch (RuntimeException | LinkageError error) {
            logOnce("ANYCAM_PREVIEW_LUT_RESTORE_FAILED " + error);
        } finally {
            restoring = false;
        }
    }

    private static Object resolveEngine(Activity activity) {
        try {
            if (effectControllerClass != null) {
                Object controller = XposedHelpers.callStaticMethod(effectControllerClass, "u");
                Object engine = engineFromEffectController(controller);
                if (engine != null) return engine;
            }
        } catch (RuntimeException | LinkageError ignored) { }
        if (activity != null) {
            try {
                Object engine = XposedHelpers.getObjectField(activity, "E0");
                if (engine != null) return engine;
            } catch (RuntimeException ignored) { }
        }
        return null;
    }

    private static Object engineFromEffectController(Object controller) {
        if (controller == null) return null;
        try {
            Object ref = XposedHelpers.getObjectField(controller, "V");
            if (ref instanceof WeakReference<?> weak) return weak.get();
        } catch (RuntimeException ignored) { }
        return null;
    }

    /**
     * The module's bundled XposedHelpers shim only has callMethod(Object, String, Object...), so a
     * Class[] signature argument is passed through as a plain argument and nothing ever matches.
     * Resolve the exact overload with plain reflection instead.
     */
    private static Object invokeExact(Object target, String name, Class<?>[] types, Object... args) {
        for (Class<?> type = target.getClass(); type != null; type = type.getSuperclass()) {
            try {
                java.lang.reflect.Method method = type.getDeclaredMethod(name, types);
                method.setAccessible(true);
                return method.invoke(target, args);
            } catch (NoSuchMethodException next) {
                // Keep walking up the hierarchy.
            } catch (java.lang.reflect.InvocationTargetException error) {
                Throwable cause = error.getCause();
                throw cause instanceof RuntimeException runtime ? runtime : new IllegalStateException(cause);
            } catch (IllegalAccessException error) {
                throw new IllegalStateException(error);
            }
        }
        throw new IllegalArgumentException("No method " + target.getClass().getName() + "." + name
                + Arrays.toString(types));
    }

    private static void logOnce(String message) {
        if (!loggedFailure) {
            loggedFailure = true;
            LeicaFlavor.log(message);
        }
    }
}
