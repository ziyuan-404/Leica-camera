package com.kobbin.leicaflavor;

import android.app.Application;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.text.Layout;
import android.text.StaticLayout;
import android.text.TextPaint;
import android.text.TextUtils;
import android.widget.ImageView;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedHelpers;
import java.lang.reflect.Array;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/** Extends the photo filter catalog of the 17 Ultra 6.7.000500.0 LCC theme. */
final class PaletteFilterHooks {
    private static final int PHOTO_CATEGORY = 10;
    private static final int STANDARD = 0x10200;
    private static final int FIRST_LEICA_ORDINAL = 248;
    private static final int LAST_LEICA_ORDINAL = 254;
    private static final int[] RESTORED_ORDINALS = {51, 52, 53, 54, 55, 56, 57, 76, 231, 230, 60,
            79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90};
    private static final int[] FILM_ORDINALS = {60, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90};
    private static final ThreadLocal<Object> FILTER_GUIDE = new ThreadLocal<>();

    static void install(ClassLoader loader) {
        Class<?> filterInfo = XposedHelpers.findClass("j3.b", loader);
        Class<?> factory = XposedHelpers.findClass("Ii.i0", loader);
        Class<?> drawables = XposedHelpers.findClass("Di.n", loader);
        Class<?> strings = XposedHelpers.findClass("Di.p", loader);
        Class<?> filterTypes = XposedHelpers.findClass("p3.d", loader);
        Object enumValues = XposedHelpers.callStaticMethod(filterTypes, "values");

        ArrayList<Object> originals = new ArrayList<>();
        build(factory, "o", enumValues, originals, 51, 52, 53, 54, 55, 56);
        build(factory, "n", enumValues, originals, 57, 76);
        build(factory, "b", enumValues, originals, 231, 230);
        build(factory, "q", enumValues, originals, 83, 84, 85, 86, 87, 88, 89, 90);
        originals.add(film(filterInfo, strings, drawables, 60, 10, "negative_film"));
        originals.add(film(filterInfo, strings, drawables, 79, 11, "600_f"));
        originals.add(film(filterInfo, strings, drawables, 80, 12, "bf_70"));
        originals.add(film(filterInfo, strings, drawables, 81, 56, "r_600"));
        originals.add(film(filterInfo, strings, drawables, 82, 57, "p_100f"));

        Map<Integer, Object> catalog = new HashMap<>();
        Map<String, Integer> labels = new HashMap<>();
        for (Object filter : originals) {
            int id = filterId(filter);
            catalog.put(id, filter);
            labels.put(Integer.toString(id), XposedHelpers.getIntField(filter, "c"));
        }
        // These films have no dedicated stock palette. Use the nearest built-in color card.
        String[] filmPalettes = {"color_effect_palette_nc", "color_effect_palette_v_5207",
                "master_filter_palette_color_monochrome_mm", "color_effect_palette_c_64",
                "color_effect_palette_cc", "color_effect_palette_vivid", "color_effect_palette_c_64",
                "color_effect_palette_v_5207", "color_effect_palette_h_400", "color_effect_palette_image_p_160nc",
                "color_effect_palette_soft", "color_effect_palette_original", "color_effect_palette_neutral"};
        for (int index = 0; index < FILM_ORDINALS.length; index++) {
            setPaletteIfMissing(catalog.get(photoId(FILM_ORDINALS[index])),
                    resource(drawables, filmPalettes[index]));
        }
        for (int ordinal : RESTORED_ORDINALS) {
            if (!catalog.containsKey(photoId(ordinal))) {
                throw new IllegalStateException("Missing stock photo filter " + ordinal);
            }
        }
        Map<Integer, Integer> lccPalettes = Map.of(
                STANDARD, resource(drawables, "color_effect_palette_original"),
                photoId(248), resource(drawables, "master_filter_palette_color_blue_mm"), // Chrome
                photoId(249), resource(drawables, "color_effect_palette_soft"), // Classic
                photoId(250), resource(drawables, "color_effect_palette_v_5207"), // Contemporary
                photoId(251), resource(drawables, "color_palette_effect_image_vivid"), // Eternal
                photoId(252), resource(drawables, "cinematic_lut_filter_palette_color_crim"), // Brass
                photoId(253), resource(drawables, "color_effect_palette_clearness"), // Teal
                photoId(254), resource(drawables, "master_filter_palette_color_monochrome_hc_mm") // I Model A
        );

        installGuide(loader);
        installLabels(loader, labels);
        Map<String, Integer> order = new HashMap<>();
        order.put(Integer.toString(STANDARD), 0);
        for (int ordinal = FIRST_LEICA_ORDINAL; ordinal <= LAST_LEICA_ORDINAL; ordinal++) {
            order.put(Integer.toString(photoId(ordinal)), order.size());
        }
        for (int ordinal : RESTORED_ORDINALS) {
            order.put(Integer.toString(photoId(ordinal)), order.size());
        }
        installPhotoOrder(loader, order);
        // EffectController and the LCC provider both consume this native photo catalog.
        XposedHelpers.findAndHookMethod("E9.i", loader, "c", new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.hasThrowable() || !(param.getResult() instanceof ArrayList<?> stock) || stock.isEmpty()) return;
                ArrayList<Object> merged = new ArrayList<>(stock);
                Set<Integer> present = new HashSet<>();
                for (Object filter : stock) {
                    int id = filterId(filter);
                    present.add(id);
                    Object master = catalog.get(id);
                    if (master != null) {
                        XposedHelpers.setObjectField(filter, "c", XposedHelpers.getIntField(master, "c"));
                        setPaletteIfMissing(filter, XposedHelpers.getIntField(master, "f"));
                    } else if (lccPalettes.containsKey(id)) {
                        setPaletteIfMissing(filter, lccPalettes.get(id));
                    }
                }
                for (int ordinal : RESTORED_ORDINALS) {
                    int id = photoId(ordinal);
                    if (!present.contains(id)) merged.add(catalog.get(id));
                }
                merged.sort(Comparator.comparingInt(filter -> rank(order, Integer.toString(filterId(filter)))));
                param.setResult(merged);
            }
        });
        LeicaFlavor.log("PALETTE_PHOTO_FILTERS_READY masterAndFilm=" + catalog.size() + " lcc=" + lccPalettes.size());
    }

    private static void build(Class<?> factory, String method, Object values, ArrayList<Object> output,
                              int... ordinals) {
        Object selection = Array.newInstance(values.getClass().getComponentType(), ordinals.length);
        for (int index = 0; index < ordinals.length; index++) {
            Array.set(selection, index, Array.get(values, ordinals[index]));
        }
        XposedHelpers.callStaticMethod(factory, method, selection, output);
    }

    private static Object film(Class<?> info, Class<?> strings, Class<?> drawables, int ordinal, int generalId,
                               String suffix) {
        Object filter = XposedHelpers.newInstance(info, PHOTO_CATEGORY, ordinal,
                resource(strings, "color_effect_entry_" + suffix), resource(drawables, "color_effect_image_" + suffix),
                0, ordinal, "NORMAL");
        XposedHelpers.setObjectField(filter, "l", generalId);
        return filter;
    }

    private static void installLabels(ClassLoader loader, Map<String, Integer> labels) {
        Class<?> item = XposedHelpers.findClass("com.android.camera.data.data.d", loader);
        XposedHelpers.findAndHookMethod("com.android.camera.fragment.G", loader, "m", item, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.hasThrowable() || param.args[0] == null) return;
                ImageView label = (ImageView) XposedHelpers.getObjectField(param.thisObject, "a");
                if (label == null) return;
                String id = (String) XposedHelpers.getObjectField(param.args[0], "r");
                Integer title = labels.get(id);
                label.setContentDescription(null);
                if (title == null || XposedHelpers.getIntField(param.args[0], "l") != title) return;

                String name = label.getContext().getString(title);
                if (Integer.toString(photoId(231)).equals(id)) name = "NC " + name;
                if (Integer.toString(photoId(230)).equals(id)) name = "CC " + name;
                int size = label.getLayoutParams().width;
                if (size <= 0) return;
                TextPaint paint = new TextPaint(TextPaint.ANTI_ALIAS_FLAG);
                paint.setColor(Color.WHITE);
                paint.setTextSize(size * 0.28f);
                StaticLayout text = StaticLayout.Builder.obtain(name, 0, name.length(), paint, size)
                        .setAlignment(Layout.Alignment.ALIGN_CENTER)
                        .setMaxLines(2)
                        .setEllipsize(TextUtils.TruncateAt.END)
                        .setIncludePad(false)
                        .build();
                Bitmap image = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888);
                image.setDensity(label.getResources().getDisplayMetrics().densityDpi);
                Canvas canvas = new Canvas(image);
                canvas.translate(0, (size - text.getHeight()) / 2f);
                text.draw(canvas);
                label.setImageBitmap(image);
                label.setContentDescription(name);
            }
        });
    }

    private static void installPhotoOrder(ClassLoader loader, Map<String, Integer> order) {
        XC_MethodHook componentOrder = new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.hasThrowable()
                        || !(XposedHelpers.callMethod(param.thisObject, "getItems") instanceof List<?> rows)) return;
                ArrayList<Object> sorted = new ArrayList<>(rows);
                if (sorted.stream().noneMatch(row -> isLeicaPhotoId(XposedHelpers.getObjectField(row, "r")))) return;
                sorted.sort(Comparator.comparingInt(row -> rank(order, XposedHelpers.getObjectField(row, "r"))));
                if (!sorted.equals(rows)) {
                    XposedHelpers.setObjectField(param.thisObject, "mItems", sorted);
                }
            }
        };
        XposedHelpers.findAndHookMethod("w2.P", loader, "c", int.class, Map.class, componentOrder);
        XposedHelpers.findAndHookMethod("w2.P", loader, "f", int.class, componentOrder);

        XC_MethodHook workspaceOrder = new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam param) {
                if (param.hasThrowable()) return;
                @SuppressWarnings("unchecked")
                List<Object> rows = (List<Object>) XposedHelpers.callMethod(param.thisObject, "getList");
                ArrayList<Integer> slots = new ArrayList<>();
                ArrayList<Object> official = new ArrayList<>();
                for (int index = 0; index < rows.size(); index++) {
                    Object row = rows.get(index);
                    if (XposedHelpers.getBooleanField(row, "p")) {
                        slots.add(index);
                        official.add(row);
                    }
                }
                if (official.stream().noneMatch(row -> isLeicaPhotoId(workspaceFilterId(row)))) return;
                official.sort(Comparator.comparingInt(row -> rank(order, workspaceFilterId(row))));
                boolean moved = false;
                for (int index = 0; index < slots.size(); index++) {
                    int slot = slots.get(index);
                    Object row = official.get(index);
                    if (rows.get(slot) != row) {
                        rows.set(slot, row);
                        XposedHelpers.callMethod(row, "Y", slot);
                        moved = true;
                    }
                }
                if (moved && Boolean.FALSE.equals(param.getResult())) param.setResult(true);
            }
        };
        String workspace = "com.android.camera.features.mode.capture.d";
        XposedHelpers.findAndHookMethod(workspace, loader, "C", Application.class, int.class, workspaceOrder);
        XposedHelpers.findAndHookMethod(workspace, loader, "Q", int.class, Context.class,
                ConcurrentHashMap.class, workspaceOrder);
    }

    private static Object workspaceFilterId(Object row) {
        return XposedHelpers.callMethod(row, "I", "pref_camera_shader_coloreffect_key");
    }

    private static boolean isLeicaPhotoId(Object id) {
        for (int ordinal = FIRST_LEICA_ORDINAL; ordinal <= LAST_LEICA_ORDINAL; ordinal++) {
            if (Integer.toString(photoId(ordinal)).equals(id)) return true;
        }
        return false;
    }

    private static int rank(Map<String, Integer> order, Object id) {
        return order.getOrDefault(id, Integer.MAX_VALUE);
    }

    private static void installGuide(ClassLoader loader) {
        // The LCC comparison guide needs stock sample pairs. Use a private list for the guide.
        XposedHelpers.findAndHookMethod("E9.e", loader, "Ds", new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam param) {
                FILTER_GUIDE.set(param.thisObject);
            }

            @Override protected void afterHookedMethod(MethodHookParam param) {
                FILTER_GUIDE.remove();
            }
        });
        XposedHelpers.findAndHookMethod("E9.b", loader, "Cs", String.class, List.class, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam param) {
                Object guide = FILTER_GUIDE.get();
                if (guide == null || !(param.args[1] instanceof List<?> rows)
                        || XposedHelpers.getBooleanField(guide, "b0")) return;
                ArrayList<Object> withSamples = new ArrayList<>();
                boolean selectionInGuide = false;
                for (Object row : rows) {
                    if (XposedHelpers.getObjectField(row, "p") instanceof List<?> samples && !samples.isEmpty()) {
                        withSamples.add(row);
                        selectionInGuide |= XposedHelpers.getObjectField(row, "r").equals(param.args[0]);
                    }
                }
                if (withSamples.isEmpty() || withSamples.size() == rows.size()) return;
                XposedHelpers.setObjectField(guide, "R", withSamples);
                param.args[1] = withSamples;
                if (!selectionInGuide) param.setResult(0);
            }
        });
    }

    private static int resource(Class<?> table, String name) {
        return XposedHelpers.getStaticIntField(table, name);
    }

    private static int filterId(Object filter) {
        return (int) XposedHelpers.callMethod(filter, "a");
    }

    private static int photoId(int ordinal) {
        return (PHOTO_CATEGORY << 16) | ordinal;
    }

    private static void setPaletteIfMissing(Object filter, int drawable) {
        if (XposedHelpers.getIntField(filter, "f") == 0) {
            XposedHelpers.setObjectField(filter, "f", drawable);
        }
    }
}
