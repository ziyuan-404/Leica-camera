package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.media.ExifInterface;
import android.net.Uri;
import android.os.Looper;
import android.view.View;
import android.widget.ImageView;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import java.io.IOException;
import java.io.InputStream;
import java.lang.reflect.Method;
import java.util.WeakHashMap;
import java.util.concurrent.ForkJoinPool;

final class M10REditorLabel {
    static final String EXIF_TAG = ExifInterface.TAG_IMAGE_DESCRIPTION;
    static final String MARKER = "LeicaFlavor/MomentStyle/M10R/1";
    private static final int MODE_ICON = 0x7f0b0594;
    private static final int M10R_DRAWABLE = 0x7f080645;

    private static final class Lookup {
        final Uri uri;
        boolean marked;

        Lookup(Uri uri) {
            this.uri = uri;
        }
    }

    static void install(ClassLoader loader) throws ReflectiveOperationException {
        Class<?> fragment = Class.forName("xv.o", false, loader);
        Class<?> style = Class.forName("com.miui.mediaeditor.legendary.e", false, loader);
        Class<?> editor = Class.forName("com.miui.mediaeditor.legendary.LegendaryActivity", false, loader);
        Method bind = fragment.getDeclaredMethod("p1", style);
        Method activity = fragment.getMethod("getActivity");
        Method view = fragment.getMethod("getView");
        if (fragment.getClassLoader() != loader || editor.getClassLoader() != loader
                || style.getClassLoader() != loader || !style.isEnum() || bind.getReturnType() != void.class
                || !Activity.class.isAssignableFrom(activity.getReturnType()) || view.getReturnType() != View.class) {
            throw new IllegalStateException("Unexpected enhancement header contract");
        }

        WeakHashMap<ImageView, Lookup> lookups = new WeakHashMap<>();
        XposedBridge.hookMethod(bind, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.hasThrowable() || Looper.myLooper() != Looper.getMainLooper()) return;
                try {
                    Object bindingOwner = param.thisObject;
                    Activity owner = (Activity) activity.invoke(bindingOwner);
                    View root = (View) view.invoke(bindingOwner);
                    if (owner == null || owner.getClass() != editor || root == null) return;
                    View target = root.findViewById(MODE_ICON);
                    if (!(target instanceof ImageView)) return;
                    ImageView icon = (ImageView) target;
                    String name = ((Enum<?>) param.args[0]).name();
                    Uri uri = sourceUri(owner);
                    if (!"M9".equals(name) || uri == null
                            || !("content".equals(uri.getScheme()) || "file".equals(uri.getScheme()))) {
                        lookups.remove(icon);
                        return;
                    }
                    Lookup existing = lookups.get(icon);
                    if (existing != null && uri.equals(existing.uri)) {
                        if (existing.marked) icon.setImageResource(M10R_DRAWABLE);
                        return;
                    }

                    Lookup lookup = new Lookup(uri);
                    lookups.put(icon, lookup);
                    Context context = owner.getApplicationContext();
                    ForkJoinPool.commonPool().execute(() -> {
                        if (!hasMarker(context, uri)) return;
                        owner.runOnUiThread(() -> {
                            if (lookups.get(icon) != lookup || owner.isFinishing() || owner.isDestroyed()
                                    || !uri.equals(sourceUri(owner))) return;
                            try {
                                if (view.invoke(bindingOwner) != root) return;
                            } catch (ReflectiveOperationException unavailable) {
                                return;
                            }
                            lookup.marked = true;
                            icon.setImageResource(M10R_DRAWABLE);
                            LeicaFlavor.log("M10R_EDITOR_LABEL_APPLIED");
                        });
                    });
                } catch (ReflectiveOperationException | RuntimeException unavailable) {
                    LeicaFlavor.log("M10R_EDITOR_LABEL_UNAVAILABLE " + unavailable.getClass().getSimpleName());
                }
            }
        });
    }

    private static Uri sourceUri(Activity activity) {
        Intent intent = activity.getIntent();
        return intent == null ? null : intent.getData();
    }

    private static boolean hasMarker(Context context, Uri uri) {
        try (InputStream input = context.getContentResolver().openInputStream(uri)) {
            return input != null && MARKER.equals(new ExifInterface(input).getAttribute(EXIF_TAG));
        } catch (IOException | RuntimeException unavailable) {
            return false;
        }
    }
}
