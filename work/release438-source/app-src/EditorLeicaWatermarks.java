package com.kobbin.leicaflavor;

import android.app.Application;
import android.content.Context;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Looper;
import android.util.Log;
import com.kobbin.leicaflavor.compat.XC_MethodHook;
import com.kobbin.leicaflavor.compat.XposedBridge;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Adds the matching camera templates to the current editor's native watermark catalogue. */
final class EditorLeicaWatermarks {
    private static final String TAG = "LeicaEditorWatermarks";
    private static final String MENU = "com.miui.mediaeditor.photo.watermark.model.menu.";
    private static final String WATERMASK = "com.miui.mediaeditor.photo.watermask.";
    private static final String COVER_DIR = "leica-watermark-covers";
    private static final List<Integer> IDS = List.of(111, 88, 89, 90, 92, 91);

    static void install(ClassLoader loader) {
        try {
            new EditorLeicaWatermarks(loader).hook(loader);
        } catch (ReflectiveOperationException | LinkageError | RuntimeException error) {
            Log.w(TAG, "Editor watermark contract unavailable", error);
        }
    }

    private final Method application, maker, initialize, findTemplate, artwork, name, loadConfig;
    private final Field manager, itemTemplate, templateId, categoryId, downloadState, itemImage;
    private final Constructor<?> category, template, item;
    private final Class<?> cloudItem, watermarkItem, watermarkCategory;
    private volatile Map<Integer, Cover> covers = Map.of();

    private static final class Cover {
        final String name;
        final String url;
        final Object position;

        Cover(String name, String url, Object position) {
            this.name = name;
            this.url = url;
            this.position = position;
        }
    }

    private EditorLeicaWatermarks(ClassLoader loader) throws ReflectiveOperationException {
        Class<?> config = loader.loadClass("p80.f");
        Class<?> exif = loader.loadClass("qc.b");
        Class<?> engine = loader.loadClass(WATERMASK + "CloudWatermarkMaker");
        Class<?> nativeItem = loader.loadClass("com.xiaomi.cam.watermark.a");
        Class<?> editorTemplate = loader.loadClass("j70.d");
        Class<?> cloudTemplate = loader.loadClass("k70.a");
        Class<?> site = loader.loadClass("j70.d$c");
        watermarkItem = loader.loadClass(MENU + "WatermarkItem");
        watermarkCategory = loader.loadClass(MENU + "WatermarkCategory");
        cloudItem = loader.loadClass(MENU + "CloudWatermarkItem");
        application = Class.forName("android.app.ActivityThread").getMethod("currentApplication");
        maker = loader.loadClass(WATERMASK + "c").getMethod("d");
        initialize = engine.getMethod("l", boolean.class);
        findTemplate = loader.loadClass("ll0.n0").getMethod("e", String.class);
        artwork = nativeItem.getMethod("x", nativeItem, Context.class);
        name = nativeItem.getMethod("L");
        manager = loader.loadClass("ll0.p0").getField("o");
        loadConfig = loader.loadClass("b70.b").getMethod("c", config, exif, String.class, editorTemplate);
        itemTemplate = watermarkItem.getField("c");
        templateId = editorTemplate.getField("d");
        categoryId = watermarkCategory.getField("c");
        downloadState = watermarkItem.getField("e");
        itemImage = cloudItem.getField("g");
        template = cloudTemplate.getConstructor(String.class, site, int.class, ArrayList.class, List.class,
                boolean.class, int.class);
        item = cloudItem.getConstructor(cloudTemplate, String.class, String.class, String.class,
                String.class, String.class, String.class, loader.loadClass(MENU + "CloudWatermarkGuideConfig"));
        category = loader.loadClass(MENU + "LocalResourceWatermarkCategory")
                .getConstructor(int.class, String.class, String.class);
    }

    private void hook(ClassLoader loader) throws ReflectiveOperationException {
        Method scan = loader.loadClass("ll0.t").getMethod("e", File.class, ArrayList.class, boolean.class);
        Method local = loader.loadClass("x60.m").getMethod("d", loader.loadClass("p80.f"), loader.loadClass("qc.b"));
        Method merge = loader.loadClass("x60.w0").getMethod("c", Map.class, LinkedHashMap.class);
        Method refresh = loader.loadClass("b70.h").getMethod("c", watermarkItem, watermarkCategory);

        XposedBridge.hookMethod(scan, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                try {
                    Application app = (Application) application.invoke(null);
                    if (app != null && new File(app.getFilesDir(), "watermarks").equals(p.args[0])) {
                        seed(app);
                    }
                } catch (Exception | LinkageError error) {
                    Log.w(TAG, "Editor watermark material copy unavailable", error);
                }
            }
        });
        XposedBridge.hookMethod(local, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (p.hasThrowable() || !(p.getResult() instanceof Map<?, ?> original)) return;
                try {
                    Application app = (Application) application.invoke(null);
                    if (app == null) return;
                    List<Object> additions = localItems(app, p.args[0], p.args[1]);
                    p.setResult(append(original, additions, app));
                } catch (Exception | LinkageError error) {
                    Log.w(TAG, "Editor local watermark catalogue unavailable", error);
                }
            }
        });
        XposedBridge.hookMethod(merge, new XC_MethodHook() {
            @Override protected void afterHookedMethod(MethodHookParam p) {
                if (p.hasThrowable() || !(p.getResult() instanceof Map<?, ?> merged)
                        || !(p.args[0] instanceof Map<?, ?> local) || merged == local) return;
                try {
                    List<Object> additions = new ArrayList<>();
                    for (Object group : local.values()) {
                        for (Object row : (List<?>) group) if (isLocalCover(row)) additions.add(row);
                    }
                    Application app = (Application) application.invoke(null);
                    if (app != null) p.setResult(append(merged, additions, app));
                } catch (Exception | LinkageError error) {
                    Log.w(TAG, "Editor merged watermark catalogue unavailable", error);
                }
            }
        });
        XposedBridge.hookMethod(refresh, new XC_MethodHook() {
            @Override protected void beforeHookedMethod(MethodHookParam p) {
                try {
                    if (!isLocalCover(p.args[0])) return;
                    downloadState.setInt(p.args[0], 17);
                    p.setResult(null);
                } catch (ReflectiveOperationException | RuntimeException ignored) {
                    // The native refresh handles all other menu entries.
                }
            }
        });
        Log.i(TAG, "Editor watermark hooks ready");
    }

    private static void seed(Context context) throws IOException {
        Path root = context.getFilesDir().toPath().resolve("watermarks/leica");
        AssetManager assets = context.getAssets();
        for (int id : IDS) {
            String source = "watermarks/leica/" + id;
            String[] files = assets.list(source);
            if (files == null || files.length == 0) continue;
            Path folder = root.resolve(Integer.toString(id));
            Files.createDirectories(folder);
            for (String file : files) {
                Path target = folder.resolve(file);
                if (Files.exists(target)) continue;
                Path staged = Files.createTempFile(folder, ".leica-", ".tmp");
                try (InputStream input = assets.open(source + "/" + file)) {
                    Files.copy(input, staged, StandardCopyOption.REPLACE_EXISTING);
                    Files.move(staged, target);
                } catch (FileAlreadyExistsException ignored) {
                    // Another editor process finished this asset first.
                } finally {
                    Files.deleteIfExists(staged);
                }
            }
        }
    }

    private List<Object> localItems(Context context, Object draft, Object exif)
            throws ReflectiveOperationException, IOException {
        if (covers.isEmpty() && Looper.myLooper() != Looper.getMainLooper()) buildCovers(context);
        List<Object> rows = new ArrayList<>();
        for (Map.Entry<Integer, Cover> entry : covers.entrySet()) {
            int id = entry.getKey();
            Cover cover = entry.getValue();
            String key = Integer.toString(id);
            Object data = template.newInstance(cover.name, cover.position, id, null, null, false, 8 | 16 | 32);
            try {
                if (!Boolean.TRUE.equals(loadConfig.invoke(null, draft, exif, key, data))) continue;
            } catch (ReflectiveOperationException | LinkageError error) {
                Log.w(TAG, "Editor watermark config unavailable for " + id, error);
                continue;
            }
            Object row = item.newInstance(data, key, cover.name, cover.url, "", "leica", "Cloud", null);
            downloadState.setInt(row, 17);
            rows.add(row);
        }
        return rows;
    }

    private synchronized void buildCovers(Context context) throws ReflectiveOperationException, IOException {
        if (!covers.isEmpty()) return;
        if (!Boolean.TRUE.equals(initialize.invoke(maker.invoke(null), false))) return;
        Map<Integer, Cover> available = new LinkedHashMap<>();
        Object nativeManager = manager.get(null);
        Path directory = context.getCacheDir().toPath().resolve(COVER_DIR);
        Files.createDirectories(directory);
        Class<?> site = template.getParameterTypes()[1];
        for (int id : IDS) {
            Object nativeTemplate = findTemplate.invoke(nativeManager, Integer.toString(id));
            if (nativeTemplate == null) continue;
            try {
                Path cover = directory.resolve(id + ".webp");
                if (!Files.isRegularFile(cover) || Files.size(cover) == 0) {
                    Bitmap bitmap = (Bitmap) artwork.invoke(null, nativeTemplate, context);
                    if (bitmap == null) continue;
                    Path staged = Files.createTempFile(directory, ".cover-", ".tmp");
                    try {
                        try (OutputStream output = Files.newOutputStream(staged)) {
                            if (!bitmap.compress(Bitmap.CompressFormat.WEBP_LOSSY, 88, output)) continue;
                        }
                        Files.move(staged, cover, StandardCopyOption.REPLACE_EXISTING);
                    } finally {
                        Files.deleteIfExists(staged);
                    }
                }
                String title = (String) name.invoke(nativeTemplate);
                String position = switch (id) {
                    case 88, 89 -> "INSIDE_OUTSIDE";
                    case 91 -> "INSIDE";
                    default -> "OUTSIDE";
                };
                Object type = site.getMethod("valueOf", String.class).invoke(null, position);
                available.put(id, new Cover(title, Uri.fromFile(cover.toFile()).toString(), type));
            } catch (Exception | LinkageError error) {
                Log.w(TAG, "Editor watermark cover unavailable for " + id, error);
            }
        }
        covers = available;
        Log.i(TAG, "Editor watermark templates available " + available.keySet());
    }

    private boolean isLocalCover(Object row) throws IllegalAccessException {
        if (!cloudItem.isInstance(row)) return false;
        Cover cover = covers.get(templateId.getInt(itemTemplate.get(row)));
        return cover != null && cover.url.equals(itemImage.get(row));
    }

    private Map<?, ?> append(Map<?, ?> original, List<Object> additions, Context context)
            throws ReflectiveOperationException {
        if (additions.isEmpty()) return original;
        Object leica = null;
        for (Object group : original.keySet()) {
            if ("leica".equals(categoryId.get(group))) {
                leica = group;
                break;
            }
        }
        Map<Object, Object> output = new LinkedHashMap<>(original);
        if (leica == null) {
            int icon = context.getResources().getIdentifier("photo_watermark_category_cover_leica", "drawable",
                    context.getPackageName());
            int title = context.getResources().getIdentifier("photo_editor_gallery_frame_tab_leica", "string",
                    context.getPackageName());
            leica = category.newInstance(icon, "leica", title == 0 ? "Leica" : context.getString(title));
        }
        // The cloud response can contain the same ID with an unavailable download.
        // Keep the six photo-compatible local rows in camera order after every refresh.
        Map<Integer, Object> local = new LinkedHashMap<>();
        for (Object row : additions) local.put(templateId.getInt(itemTemplate.get(row)), row);
        List<Object> combined = new ArrayList<>(local.values());
        if (original.get(leica) instanceof List<?> rows) {
            for (Object row : rows) {
                if (!local.containsKey(templateId.getInt(itemTemplate.get(row)))) combined.add(row);
            }
        }
        output.put(leica, combined);
        return output;
    }
}
