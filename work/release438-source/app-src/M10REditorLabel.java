package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.DrawableWrapper;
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
    static final String MP_MARKER = "LeicaFlavor/MomentStyle/MP240/1";
    static final String FUJI_MARKER = "LeicaFlavor/MomentStyle/X100VI/1";
    static final String OPPO_MARKER = "LeicaFlavor/MomentStyle/OPPOX9U/1";
    static final String ARRI_MARKER = "LeicaFlavor/MomentStyle/ARRILogC3/1";
    static final String X2D_MARKER = "LeicaFlavor/MomentStyle/X2D/1";
    static final String FILM_MARKER = "LeicaFlavor/MomentStyle/FotuFilm/1";
    private static final String VERIFIED_PHOTOS = "leica_anycam_verified_photos";
    private static final int MODE_ICON = 0x7f0b0594;
    private static final int M10R_DRAWABLE = 0x7f080645;

    private static final class Lookup {
        final Uri uri;
        String marker;

        Lookup(Uri uri) {
            this.uri = uri;
        }
    }

    static void install(ClassLoader loader) throws ReflectiveOperationException {
        install(loader, "xv.o");
    }

    static void installCurrent(ClassLoader loader) throws ReflectiveOperationException {
        // 2.10.43.1.4 retains the native icon and binder contract in yv.o.
        install(loader, "yv.o");
    }

    private static void install(ClassLoader loader, String fragmentName) throws ReflectiveOperationException {
        Class<?> fragment = Class.forName(fragmentName, false, loader);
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
                        restoreLeftLogo(icon);
                        return;
                    }
                    Lookup existing = lookups.get(icon);
                    if (existing != null && uri.equals(existing.uri)) {
                        if (existing.marker != null) applyMarker(icon, existing.marker);
                        return;
                    }

                    Lookup lookup = new Lookup(uri);
                    lookups.put(icon, lookup);
                    restoreLeftLogo(icon);
                    Context context = owner.getApplicationContext();
                    ForkJoinPool.commonPool().execute(() -> {
                        String marker = findMarker(context, uri);
                        if (marker == null) return;
                        owner.runOnUiThread(() -> {
                            if (lookups.get(icon) != lookup || owner.isFinishing() || owner.isDestroyed()
                                    || !uri.equals(sourceUri(owner))) return;
                            try {
                                if (view.invoke(bindingOwner) != root) return;
                            } catch (ReflectiveOperationException unavailable) {
                                return;
                            }
                            lookup.marker = marker;
                            applyMarker(icon, marker);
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

    private static String findMarker(Context context, Uri uri) {
        try (InputStream input = context.getContentResolver().openInputStream(uri)) {
            if (input == null) return null;
            ExifInterface exif = new ExifInterface(input);
            String marker = exif.getAttribute(EXIF_TAG);
            if (isSupportedMarker(marker)) return marker;
            // A confirmed capture made before EXIF tagging can be associated locally by
            // its original filename and exact exposure time, without rewriting the JPEG.
            String segment = uri.getLastPathSegment();
            if (segment == null) return null;
            String name = segment.substring(segment.lastIndexOf('/') + 1);
            String taken = exif.getAttribute(ExifInterface.TAG_DATETIME_ORIGINAL);
            String fraction = exif.getAttribute(ExifInterface.TAG_SUBSEC_TIME_ORIGINAL);
            if (!name.matches("IMG_[0-9]{8}_[0-9]{6}(?:_[0-9]+)?\\.jpg") || taken == null || fraction == null) return null;
            String stored = context.getSharedPreferences(VERIFIED_PHOTOS, Context.MODE_PRIVATE)
                    .getString(name + "|" + taken + "|" + fraction, null);
            return isSupportedMarker(stored) && !MARKER.equals(stored) ? stored : null;
        } catch (IOException | RuntimeException unavailable) {
            return null;
        }
    }

    /** The stock header draws the round Leica mark in its own view, left of the model label. */
    private static final WeakHashMap<ImageView, Drawable> LEFT_ORIGINAL = new WeakHashMap<>();
    private static final WeakHashMap<ImageView, ImageView> LEFT_LOGO = new WeakHashMap<>();

    private static ImageView leftLogo(ImageView icon) {
        ImageView known = LEFT_LOGO.get(icon);
        if (known != null && known.isAttachedToWindow()) return known;
        int[] at = new int[2], other = new int[2];
        icon.getLocationOnScreen(at);
        float centerY = at[1] + icon.getHeight() / 2f;
        ImageView best = null;
        int bestGap = Integer.MAX_VALUE;
        android.view.ViewParent parent = icon.getParent();
        for (int level = 0; level < 3 && parent instanceof android.view.ViewGroup group; level++, parent = group.getParent()) {
            java.util.ArrayDeque<View> queue = new java.util.ArrayDeque<>();
            queue.add(group);
            while (!queue.isEmpty()) {
                View v = queue.poll();
                if (v instanceof android.view.ViewGroup g) for (int i = 0; i < g.getChildCount(); i++) queue.add(g.getChildAt(i));
                if (!(v instanceof ImageView image) || v == icon || v.getVisibility() != View.VISIBLE
                        || image.getDrawable() == null || v.getWidth() <= 0) continue;
                v.getLocationOnScreen(other);
                int gap = at[0] - (other[0] + v.getWidth());
                boolean sameRow = Math.abs(other[1] + v.getHeight() / 2f - centerY) < icon.getHeight() * 1.5f;
                boolean round = Math.abs(v.getWidth() - v.getHeight()) <= Math.max(4, v.getHeight() / 8);
                if (sameRow && round && gap >= -4 && gap < bestGap) { best = image; bestGap = gap; }
            }
            if (best != null) break;
        }
        if (best != null) LEFT_LOGO.put(icon, best);
        return best;
    }

    private static boolean replaceLeftLogo(ImageView icon, Drawable brand) {
        ImageView logo = leftLogo(icon);
        if (logo == null || brand == null) return false;
        if (!LEFT_ORIGINAL.containsKey(icon)) LEFT_ORIGINAL.put(icon, logo.getDrawable());
        logo.setImageDrawable(brand);
        return true;
    }

    private static void restoreLeftLogo(ImageView icon) {
        Drawable original = LEFT_ORIGINAL.remove(icon);
        ImageView logo = LEFT_LOGO.get(icon);
        if (original != null && logo != null) logo.setImageDrawable(original);
    }

    /** Let the label view grow to the full model name instead of clipping it at the stock width. */
    private static void fitLabel(ImageView icon) {
        android.view.ViewGroup.LayoutParams lp = icon.getLayoutParams();
        if (lp != null && lp.width != android.view.ViewGroup.LayoutParams.WRAP_CONTENT) {
            lp.width = android.view.ViewGroup.LayoutParams.WRAP_CONTENT;
            icon.setLayoutParams(lp);
        }
        icon.setAdjustViewBounds(true);
        icon.setMaxWidth(Integer.MAX_VALUE);
        icon.setScaleType(ImageView.ScaleType.FIT_START);
    }

    private static void applyMarker(ImageView icon, String marker) {
        if (MARKER.equals(marker) || MP_MARKER.equals(marker)) restoreLeftLogo(icon);
        if (MARKER.equals(marker)) {
            icon.setImageResource(M10R_DRAWABLE);
            LeicaFlavor.log("M10R_EDITOR_LABEL_APPLIED");
            return;
        }
        try {
            Drawable stock = icon.getDrawable();
            if (stock == null) return;
            if (stock instanceof ModelName current) stock = current.getDrawable();
            Drawable brand = MP_MARKER.equals(marker) ? null : wordmark(icon.getContext(), marker);
            boolean brandOnLeft = replaceLeftLogo(icon, brand);
            icon.setImageDrawable(new ModelName(icon.getContext(), stock, marker, brandOnLeft ? null : brand));
            fitLabel(icon);
            icon.setContentDescription(contentDescription(marker));
            LeicaFlavor.log("ANYCAM_EDITOR_LABEL_APPLIED " + marker);
        } catch (Exception | LinkageError unavailable) {
            LeicaFlavor.log("ANYCAM_EDITOR_LABEL_UNAVAILABLE " + unavailable);
        }
    }

    private static boolean isSupportedMarker(String marker) {
        if (marker == null) return false;
        if (MARKER.equals(marker) || MP_MARKER.equals(marker) || FUJI_MARKER.equals(marker)
                || OPPO_MARKER.equals(marker) || ARRI_MARKER.equals(marker)
                || X2D_MARKER.equals(marker) || FILM_MARKER.equals(marker)) return true;
        if (marker.startsWith(FILM_MARKER + "/")) {
            String stock = marker.substring(FILM_MARKER.length() + 1);
            return stock.matches("[a-zA-Z0-9_-]{1,32}");
        }
        return false;
    }

    private static String contentDescription(String marker) {
        if (FUJI_MARKER.equals(marker)) return "富士 X100VI";
        if (OPPO_MARKER.equals(marker)) return "OPPO Find X9 Ultra";
        if (ARRI_MARKER.equals(marker)) return "ARRI LogC3";
        if (X2D_MARKER.equals(marker)) return "哈苏 X2D II";
        if (FILM_MARKER.equals(marker) || marker.startsWith(FILM_MARKER + "/")) return "FotuFilm 胶片";
        return "徕卡 M (Typ 240) / M-P";
    }

    private static String modelLabel(String marker) {
        if (FUJI_MARKER.equals(marker)) return "X100VI";
        if (OPPO_MARKER.equals(marker)) return "X9U";
        if (ARRI_MARKER.equals(marker)) return "LogC3";
        if (X2D_MARKER.equals(marker)) return "X2D II";
        if (FILM_MARKER.equals(marker)) return "FILM";
        if (marker.startsWith(FILM_MARKER + "/")) {
            return marker.substring(FILM_MARKER.length() + 1).toUpperCase(java.util.Locale.ROOT);
        }
        return "M-P";
    }

    /** Round brand logo (image) drawn where the stock label shows the Leica mark (M-P keeps the stock one). */
    private static Drawable wordmark(Context context, String marker) {
        String name = FUJI_MARKER.equals(marker) ? "fuji_badge"
                : OPPO_MARKER.equals(marker) ? "oppo_badge"
                : ARRI_MARKER.equals(marker) ? "arri_badge"
                : X2D_MARKER.equals(marker) ? "x2d_badge"
                : FILM_MARKER.equals(marker) || marker.startsWith(FILM_MARKER + "/") ? "film_badge" : null;
        if (name == null) return null;
        try {
            UltraPickerResources.attach(context);
            return context.getDrawable(UltraPickerResources.id(context, name, "drawable"));
        } catch (Exception | LinkageError unavailable) {
            LeicaFlavor.log("ANYCAM_EDITOR_LOGO_UNAVAILABLE " + name + " " + unavailable);
            return null;
        }
    }

    private static final class ModelName extends DrawableWrapper {
        private final String label;
        private final int width, height;
        private final boolean nativeLeicaWordmark;
        private final Drawable brand;
        private final float brandAspect;
        private final float fontSize;
        private final Paint paint;
        private final Rect glyphs = new Rect();

        ModelName(Context context, Drawable stock, String marker, Drawable inlineBrand) {
            super(stock);
            label = modelLabel(marker);
            nativeLeicaWordmark = MP_MARKER.equals(marker);
            brand = nativeLeicaWordmark ? null : inlineBrand;
            brandAspect = brand == null || brand.getIntrinsicHeight() <= 0 ? 0
                    : brand.getIntrinsicWidth() / (float) brand.getIntrinsicHeight();
            height = stock.getIntrinsicHeight();
            paint = MomentModelTypography.paint(context, 0xffffffff);
            // The native gallery labels are 12 dp high with 10.8 dp capitals.
            fontSize = MomentModelTypography.fontSize(paint, height * .9f);
            paint.setTextSize(fontSize);
            width = Math.max(stock.getIntrinsicWidth(), Math.round(textStart(height / 12f) + paint.measureText(label) + height / 6f));
        }

        @Override public int getIntrinsicWidth() { return width; }
        @Override public int getIntrinsicHeight() { return height; }

        /** Logo box in 12-unit label space: nearly the full label height. */
        private float brandHeight() { return brandAspect <= 0 ? 0 : Math.min(11.5f, 40f / brandAspect); }

        @Override public void draw(Canvas canvas) {
            Rect bounds = getBounds();
            float unit = bounds.height() / 12f;
            if (nativeLeicaWordmark) {
                int saved = canvas.save();
                getDrawable().setBounds(bounds.left, bounds.top, bounds.left + Math.round(58 * unit), bounds.bottom);
                canvas.clipRect(bounds.left, bounds.top, bounds.left + 38 * unit, bounds.bottom);
                super.draw(canvas);
                canvas.restoreToCount(saved);
            } else if (brand != null) {
                float bh = brandHeight() * unit, bw = bh * brandAspect;
                float top = bounds.exactCenterY() - bh / 2;
                brand.setBounds(bounds.left, Math.round(top), Math.round(bounds.left + bw), Math.round(top + bh));
                brand.draw(canvas);
            }
            paint.setTextSize(fontSize * bounds.height() / height);
            paint.getTextBounds(label, 0, label.length(), glyphs);
            canvas.drawText(label, bounds.left + textStart(unit) - glyphs.left, bounds.exactCenterY() - glyphs.exactCenterY(), paint);
        }

        private float textStart(float unit) {
            if (nativeLeicaWordmark) return 40 * unit;
            return brand == null ? 0 : (brandHeight() * brandAspect + 2.5f) * unit;
        }

        @Override public void setAlpha(int alpha) {
            super.setAlpha(alpha);
            paint.setAlpha(alpha);
            if (brand != null) brand.setAlpha(alpha);
            invalidateSelf();
        }

        @Override public void setColorFilter(ColorFilter filter) {
            super.setColorFilter(filter);
            paint.setColorFilter(filter);
            invalidateSelf();
        }
    }
}
