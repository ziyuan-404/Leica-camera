package com.kobbin.leicaflavor;

import android.app.Application;
import android.content.ContentResolver;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.ColorSpace;
import android.graphics.ImageDecoder;
import android.graphics.Paint;
import android.graphics.Rect;
import android.media.ExifInterface;
import android.net.Uri;
import android.os.Looper;
import android.util.Log;
import com.kobbin.leicaflavor.compat.XC_MethodHook;
import com.kobbin.leicaflavor.compat.XposedBridge;
import java.io.InputStream;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.nio.ByteBuffer;
import java.util.Arrays;
import java.util.Collections;
import java.util.Set;
import java.util.WeakHashMap;

/** Runs at the shared editor export step, before EXIF and gain-map packaging. */
final class M10REnhancementColor {
    private static final String TAG = "LeicaM10RColor";
    private static final Set<Bitmap> corrected = Collections.newSetFromMap(new WeakHashMap<>());

    static void installCurrent(ClassLoader loader) {
        try {
            if (!"popsicle-os4080".equals(StartupProperties.read("sys.leica_camera.profile"))) return;
            Class<?> saver = Class.forName("sv.p0", false, loader);
            Class<?> layout = Class.forName("rw.v", false, loader);
            Method prepare = saver.getDeclaredMethod("f", Bitmap.class, Bitmap.class, Uri.class, layout);
            if (!Modifier.isStatic(prepare.getModifiers()) || prepare.getReturnType() != void.class) return;
            Method application = Class.forName("android.app.ActivityThread").getMethod("currentApplication");
            XposedBridge.hookMethod(prepare, new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable() || Looper.myLooper() == Looper.getMainLooper()) return;
                    Bitmap result = (Bitmap) p.args[1];
                    Uri original = (Uri) p.args[2];
                    if (original == null || !("content".equals(original.getScheme()) || "file".equals(original.getScheme()))
                            || result == null || result == p.args[0] || result.isRecycled() || !result.isMutable()
                            || result.getConfig() != Bitmap.Config.ARGB_8888) return;
                    long pixels = (long) result.getWidth() * result.getHeight();
                    if (pixels < 20_000_000 || pixels > 64_000_000) return;
                    synchronized (corrected) {
                        if (!corrected.add(result)) return;
                    }
                    try {
                        Application app = (Application) application.invoke(null);
                        if (app != null) correct(app.getContentResolver(), original, result);
                    } catch (Exception | LinkageError | OutOfMemoryError error) {
                        Log.i(TAG, "M10R export unchanged: " + error.getClass().getSimpleName());
                    }
                }
            });
            Log.i(TAG, "M10R second-stage colour hook ready");
        } catch (Exception | LinkageError error) {
            Log.w(TAG, "M10R second-stage colour hook unavailable", error);
        }
    }

    private static void correct(ContentResolver resolver, Uri uri, Bitmap result) throws Exception {
        try (InputStream input = resolver.openInputStream(uri)) {
            if (input == null || !M10REditorLabel.MARKER.equals(
                    new ExifInterface(input).getAttribute(ExifInterface.TAG_IMAGE_DESCRIPTION))) return;
        }
        ColorSpace color = result.getColorSpace();
        if (color == null || color.getModel() != ColorSpace.Model.RGB) return;

        Bitmap reference = ImageDecoder.decodeBitmap(ImageDecoder.createSource(resolver, uri), (decoder, info, source) -> {
            decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            decoder.setTargetSampleSize(4);
        });
        M10RColorMatch correction;
        try {
            double scale = result.getWidth() / (double) reference.getWidth();
            if (scale < 4 || Math.abs(result.getHeight() - reference.getHeight() * scale) > 0.005 * result.getHeight()) return;
            int width = Math.round(512f * result.getWidth() / Math.max(result.getWidth(), result.getHeight()));
            int height = Math.round(512f * result.getHeight() / Math.max(result.getWidth(), result.getHeight()));
            if (Math.min(width, height) < 64) return;
            correction = M10RColorMatch.estimate(sample(reference, color, width, height),
                    sample(result, color, width, height), width, height);
        } finally {
            reference.recycle();
        }
        if (correction == null) {
            Log.i(TAG, "M10R export: no consistent green shift");
            return;
        }
        // Stage the edits before modifying the editor-owned bitmap or its attached gain map.
        ByteBuffer pixels = ByteBuffer.allocateDirect(result.getByteCount());
        result.copyPixelsToBuffer(pixels);
        correction.apply(pixels, result.getRowBytes(), result.getWidth(), result.getHeight());
        pixels.rewind();
        result.copyPixelsFromBuffer(pixels);
        Log.i(TAG, "M10R green shift corrected " + result.getWidth() + "x" + result.getHeight()
                + " red=" + Arrays.toString(correction.red) + " blue=" + Arrays.toString(correction.blue));
    }

    private static byte[] sample(Bitmap bitmap, ColorSpace color, int width, int height) {
        Bitmap scaled = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888, false, color);
        try {
            new Canvas(scaled).drawBitmap(bitmap, null, new Rect(0, 0, width, height), new Paint(Paint.FILTER_BITMAP_FLAG));
            byte[] pixels = new byte[width * height * 4];
            if (scaled.getRowBytes() == width * 4) {
                scaled.copyPixelsToBuffer(ByteBuffer.wrap(pixels));
            } else {
                ByteBuffer rows = ByteBuffer.allocate(scaled.getByteCount());
                scaled.copyPixelsToBuffer(rows);
                for (int row = 0; row < height; row++) {
                    rows.position(row * scaled.getRowBytes());
                    rows.get(pixels, row * width * 4, width * 4);
                }
            }
            return pixels;
        } finally {
            scaled.recycle();
        }
    }
}
