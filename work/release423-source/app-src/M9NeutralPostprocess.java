package com.kobbin.leicaflavor;

import android.app.Application;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.os.Build;
import android.os.Looper;
import android.os.SystemClock;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.callbacks.XC_LoadPackage;
import java.io.InputStream;
import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.Collections;
import java.util.Locale;
import java.util.Map;
import java.util.WeakHashMap;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Port of the supplied v0.1.6 M9 neutral correction. It is fail-closed and
 * remains pinned to the donor's single verified editor build.
 */
final class M9NeutralPostprocess {
    private static final String EDITOR_SHA = "92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07";
    private static final String LEGACY_INCREMENTAL = "OS4.0.4.0.XBLCNXM";
    private static final String MODERN_INCREMENTAL = "OS4.0.6.0.XBLCNXM";
    private static final Map<Bitmap, WeakReference<Bitmap>> corrected =
            Collections.synchronizedMap(new WeakHashMap<Bitmap, WeakReference<Bitmap>>());
    private static final AtomicInteger reports = new AtomicInteger();

    static void install(XC_LoadPackage.LoadPackageParam lp) {
        if (!lp.packageName.equals(lp.processName)) return;
        if (!"pandora".equals(Build.DEVICE)) {
            note("skip unsupported device/build " + Build.DEVICE + "/" + Build.VERSION.INCREMENTAL);
            return;
        }
        try {
            String incremental = Build.VERSION.INCREMENTAL;
            boolean legacy = LEGACY_INCREMENTAL.equals(incremental);
            boolean modern = MODERN_INCREMENTAL.equals(incremental)
                    || (!legacy && "pandora-os4060".equals(StartupProperties.read("sys.leica_camera.profile")));
            if (!legacy && !modern) {
                note("skip unsupported device/build " + Build.DEVICE + "/" + incremental);
                return;
            }
            if (!EDITOR_SHA.equals(LeicaFlavor.sha256(lp.appInfo.sourceDir))) {
                note("skip editor SHA mismatch");
                return;
            }
            final ClassLoader loader = lp.classLoader;
            final Class<?> renderer = Class.forName("tv.b", false, loader);
            final Method render = renderer.getDeclaredMethod("r", Bitmap.class,
                    Class.forName("tv.g$a", false, loader));
            if (render.getReturnType() != Object.class) {
                note("skip render return contract mismatch");
                return;
            }
            final Field sourceUri = renderer.getDeclaredField("b");
            sourceUri.setAccessible(true);
            XposedBridge.hookMethod(render, new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable() || !(p.getResult() instanceof Bitmap)) return;
                    Bitmap result = (Bitmap) p.getResult();
                    Bitmap replacement = correctedBitmap(p.thisObject, result, sourceUri, modern);
                    if (replacement != result) p.setResult(replacement);
                }
            });
            note("ready V1-M9 neutral correction v0.1.6");
        } catch (Throwable error) {
            note("skip hook setup " + error.getClass().getSimpleName());
        }
    }

    private static Bitmap correctedBitmap(Object owner, Bitmap result, Field sourceField, boolean modern) {
        Bitmap decoded = null;
        try {
            WeakReference<Bitmap> cached = corrected.get(result);
            Bitmap previous = cached == null ? null : cached.get();
            if (previous != null) return previous;
            if (Looper.myLooper() == Looper.getMainLooper()) throw new IllegalArgumentException("render on UI thread");
            long pixels = (long) result.getWidth() * result.getHeight();
            if (result.isRecycled() || result.getWidth() > 16384 || result.getHeight() > 16384 || pixels > 64000000L)
                throw new IllegalArgumentException("bitmap bounds");
            if (result.getConfig() != Bitmap.Config.ARGB_8888) throw new IllegalArgumentException("bitmap config");
            Object source = sourceField.get(owner);
            if (!(source instanceof Uri)) throw new IllegalArgumentException("source URI missing");
            Uri uri = (Uri) source;
            if (!Arrays.asList("content", "file").contains(uri.getScheme())) throw new IllegalArgumentException("source URI type");
            Application app = (Application) Class.forName("android.app.ActivityThread")
                    .getMethod("currentApplication").invoke(null);
            if (app == null) throw new IllegalArgumentException("application unavailable");
            BitmapFactory.Options options = new BitmapFactory.Options();
            options.inSampleSize = 4;
            options.inPreferredConfig = Bitmap.Config.ARGB_8888;
            try (InputStream input = app.getContentResolver().openInputStream(uri)) {
                if (input == null) throw new IllegalArgumentException("source stream missing");
                decoded = BitmapFactory.decodeStream(input, null, options);
            }
            if (decoded == null) throw new IllegalArgumentException("source decode");
            int alignedHeight = Math.round((decoded.getWidth() * result.getHeight()) / (float) result.getWidth());
            if (alignedHeight > decoded.getHeight() || alignedHeight < decoded.getHeight() * 0.65f)
                throw new IllegalArgumentException("source geometry");
            M9NeutralCorrection.Model model = M9NeutralCorrection.estimate(decoded, result, alignedHeight, result.getHeight());
            model.teleDaylight = readCameraProfile(owner, uri, sourceField.getDeclaringClass(), model);
            boolean recognized = model.cooledM9Input
                    || (model.sensorType == 3 && model.teleM9Input)
                    || (model.sensorType == 1 && model.m10rM9Input);
            boolean measuredWarmFallback = modern && !recognized && model.measuredMainWarmRestore();
            if (modern && !recognized && !measuredWarmFallback) return result;
            if (model.activeBins == 0 && model.sensorType != 2 && model.sensorType != 3) {
                corrected.put(result, new WeakReference<Bitmap>(result));
                note("unchanged V1-M9 no measured excess " + model.summary());
                return result;
            }
            Bitmap output = result.isMutable() ? result : result.copy(Bitmap.Config.ARGB_8888, true);
            if (output == null) throw new IllegalArgumentException("mutable bitmap allocation");
            double strength = 1.0d; // Apply full measured neutral correction before lens-matched color density.
            M9NeutralCorrection.apply(output, output.getHeight(), model, strength);
            corrected.put(result, new WeakReference<Bitmap>(output));
            corrected.put(output, new WeakReference<Bitmap>(output));
            note("applied V1-M9 profile=" + (model.teleCapture
                    ? (model.teleDaylight ? "tele-daylight" : "tele")
                    : (model.sensorType == 2 ? "ultra" : model.sensorType == 1 ? "main" : "base"))
                    + " strength=" + strength
                    + " measuredWarmFallback=" + measuredWarmFallback
                    + " chromaGain=" + (model.sensorType == 2 ? 1.25d : model.sensorType == 3 ? 1.25d : 1.0d)
                    + " hueMatch=" + (model.sensorType == 2 ? "yellow-green redLog=-0.006 blueLog=-0.082 lumaPreserved"
                            : model.sensorType == 3 ? "yellow-green redLog=-0.040 blueLog=-0.092 lumaPreserved" : "none")
                    + " pixels=" + model.correctedPixels + " bins=" + model.activeBins
                    + " local=" + model.localTiles + " samples=" + model.samples + " tiles=" + model.tiles
                    + " size=" + output.getWidth() + "x" + output.getHeight());
            return output;
        } catch (Throwable error) {
            note("skipped " + error.getClass().getSimpleName() + ": " + error.getMessage());
            return result;
        } finally {
            if (decoded != null && !decoded.isRecycled()) decoded.recycle();
        }
    }

    private static boolean readCameraProfile(Object owner, Uri uri, Class<?> renderer,
            M9NeutralCorrection.Model model) {
        try {
            ClassLoader loader = renderer.getClassLoader();
            Field metaField = renderer.getDeclaredField("e");
            metaField.setAccessible(true);
            Object meta = metaField.get(owner);
            if (meta == null) return false;
            Field dataField = meta.getClass().getDeclaredField("k");
            dataField.setAccessible(true);
            Object data = dataField.get(meta);
            if (data == null) return false;
            Field sizeField = data.getClass().getDeclaredField("b");
            sizeField.setAccessible(true);
            int size = sizeField.getInt(data);
            if (size < 1 || size > 1048576) return false;
            Method read = Class.forName("sv.l", false, loader).getDeclaredMethod("b", Uri.class,
                    Class.forName("b30.h", false, loader));
            read.setAccessible(true);
            byte[] bytes = (byte[]) read.invoke(null, uri, data);
            if (bytes == null || bytes.length != size) return false;
            Object msg = Class.forName("com.miui.mediaeditor.legendary.meta.LegendMetaProto$M9Msg", false, loader)
                    .getMethod("parseFrom", byte[].class).invoke(null, (Object) bytes);
            Object awb = msg.getClass().getMethod("getAispAwbgain").invoke(msg);
            double red = number(awb, "getRgain");
            double green = number(awb, "getGgain");
            double blue = number(awb, "getBgain");
            model.cooledM9Input = Math.abs(green - 1.0) < 0.0001 &&
                    ((Math.abs(red - 1.858190) < 0.0001 && Math.abs(blue - 2.031351) < 0.0001) ||
                     (Math.abs(red - 1.883529) < 0.0001 && Math.abs(blue - 2.001836) < 0.0001) ||
                     (Math.abs(red - 1.9215) < 0.02 && Math.abs(blue - 1.9576) < 0.02));
            model.teleM9Input = Math.abs(green - 1.0) < 0.0001 &&
                    Math.abs(red - 1.602259) < 0.0001 && Math.abs(blue - 1.729611) < 0.0001;
            model.m10rM9Input = Math.abs(green - 1.0) < 0.0001 &&
                    Math.abs(red - 2.151261) < 0.0001 && Math.abs(blue - 1.924812) < 0.0001;
            model.sensorType = (int) Math.round(number(msg, "getAispSensortype"));
            model.currentV1Raw = model.sensorType == 1
                    && !model.cooledM9Input && !model.m10rM9Input
                    && number(msg, "getAispRawWidth") == 4096
                    && number(msg, "getAispRawHeight") == 3072
                    && "1.5.260109.0".equals(msg.getClass().getMethod("getAispAlgoversion").invoke(msg));
            model.teleCapture = model.sensorType == 3;
            double iso = number(msg, "getAispIso");
            double lux = number(msg, "getAispLuxIndex");
            double cct = number(msg, "getAispCct");
            return model.teleCapture && iso > 0 && iso <= 100
                    && lux > 0 && lux <= 220 && cct >= 4300 && cct <= 7000
                    && number(msg, "getAispIndoorFlag") == 0 && number(msg, "getAispFacerectCount") == 0;
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static double number(Object value, String method) throws Exception {
        return ((Number) value.getClass().getMethod(method).invoke(value)).doubleValue();
    }

    private static void note(String message) {
        if (reports.getAndIncrement() < 12) LeicaFlavor.log("M9_NEUTRAL " + message);
    }
}
