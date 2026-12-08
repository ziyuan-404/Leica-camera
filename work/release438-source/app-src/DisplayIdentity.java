package com.kobbin.leicaflavor;

import android.os.Build;
import android.util.Log;
import com.kobbin.leicaflavor.compat.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import org.json.*;

/** Read the original display identity after donor compatibility is installed. */
public final class DisplayIdentity {
    private static String market, model, make, brand, name;
    private static int reports;
    private static void note(String text) { Log.i("LeicaDisplayIdentity", text); }
    private static String originalProperty(String key, String fallback) {
        try {
            java.lang.reflect.Method method = Class.forName("android.os.SystemProperties")
                .getDeclaredMethod("get", String.class, String.class);
            String value = (String)XposedBridge.invokeOriginalMethod(method, null, new Object[]{key, fallback});
            return value == null || value.trim().isEmpty() ? fallback : value.trim();
        } catch (Throwable unavailable) {
            note("ORIGINAL_PROPERTY_UNAVAILABLE " + key + " " + unavailable.getClass().getSimpleName());
            return fallback;
        }
    }
    public static String market() { return market; }
    public static String model() { return model; }
    public static void install(ClassLoader loader, String capturedMarket, String capturedModel) {
        // HyperChanger's Leica UI can already have replaced Build and hooked get().
        // Invoke the original Java accessor: Zygisk's native per-process spoof stays
        // visible, while unrelated Leica UI property hooks do not replace the name.
        model = originalProperty("ro.product.model", capturedModel);
        make = originalProperty("ro.product.manufacturer", Build.MANUFACTURER);
        market = originalProperty("ro.product.marketname", capturedMarket == null ? "" : capturedMarket);
        if (market.isEmpty()) market = model;
        String[] parts = logoIdentity(market);
        brand = parts[0].toUpperCase(Locale.ROOT);
        name = parts[1];
        // Keep Je.c's hardware fields intact; only the marketing-name field changes.
        try { XposedHelpers.setStaticObjectField(XposedHelpers.findClass("Je.c", loader), "h", market); }
        catch (Throwable e) { note("MARKET_FIELD_FAILED " + e); }
        try {
            XposedHelpers.findAndHookMethod("Ku.a", loader, "a", new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (!p.hasThrowable()) p.setResult(XposedHelpers.newInstance(
                        XposedHelpers.findClass("Pu.j", loader), brand, name));
                }
            });
            // Changes only display EXIF fields as the camera writes them. Depth/XMP,
            // XiaomiProduct, algorithm inputs and all image bytes stay native.
            XposedHelpers.findAndHookMethod("rf.b", loader, "R", String.class, String.class,
                new XC_MethodHook() {
                    @Override protected void beforeHookedMethod(MethodHookParam p) {
                        if ("Model".equals(p.args[0])) p.args[1] = market;
                        else if ("Make".equals(p.args[0])) p.args[1] = make;
                    }
                });
            // Normal capture may already contain a native XiaomiProduct display name.
            // The OEM appendModelMake helper only fills it when absent, so updating
            // Model alone leaves Gallery showing that pre-existing physical name.
            XposedHelpers.findAndHookMethod("k7.d", loader, "d", XposedHelpers.findClass("rf.b", loader),
                new XC_MethodHook() {
                    @Override protected void afterHookedMethod(MethodHookParam p) {
                        if (p.hasThrowable()) return;
                        Object exif = p.args[0];
                        String product = (String)XposedHelpers.callMethod(exif, "e", "XiaomiProduct");
                        if (isDisplayProduct(product))
                            XposedHelpers.callMethod(exif, "R", "XiaomiProduct", market);
                    }
                });
            java.lang.reflect.Method serializer = XposedHelpers.findClass("fs.g", loader).getDeclaredMethod("b",
                JSONArray.class, XposedHelpers.findClass("cs.e", loader),
                XposedHelpers.findClass("Gg.a0", loader), Path.class);
            XposedBridge.hookMethod(serializer, new XC_MethodHook(XC_MethodHook.PRIORITY_HIGHEST) {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (!p.hasThrowable()) try { exportLogo(p, loader); }
                    catch (Throwable e) { if (reports++ < 8) note("LOGO_EXPORT_FAILED " + e); }
                }
            });
            note("READY market=" + market + " model=" + model + " make=" + make);
        } catch (Throwable e) { note("INSTALL_FAILED " + e); }
    }
    public static String property(String key) {
        // Device and model compatibility remain the donor's; display name is separate.
        return "ro.product.marketname".equals(key) ? market : null;
    }

    private static boolean isDisplayProduct(String product) {
        // Preserve codename-valued fields used by older depth consumers.
        return product == null || product.isEmpty() || product.regionMatches(true, 0, "Xiaomi ", 0, 7);
    }

    static void installCurrentPhotoIdentity(ClassLoader loader) {
        try {
            Class<?> exifType = XposedHelpers.findClass("Bf.b", loader);
            XposedHelpers.findAndHookMethod("n7.d", loader, "d", exifType, new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable()) return;
                    Object exif = p.args[0];
                    // The OEM helper already writes the per-process display name in Model.
                    String displayModel = (String) XposedHelpers.callMethod(exif, "f", "Model");
                    String product = (String) XposedHelpers.callMethod(exif, "f", "XiaomiProduct");
                    if (displayModel != null && !displayModel.isEmpty()
                            && !displayModel.equals(product) && isDisplayProduct(product)) {
                        XposedHelpers.callMethod(exif, "U", "XiaomiProduct", displayModel);
                    }
                }
            });
            note("PHOTO_EXIF_READY camera=670005000");
        } catch (RuntimeException | LinkageError failure) {
            note("PHOTO_EXIF_INSTALL_FAILED " + failure);
        }
    }

    static String[] logoIdentity(String market) {
        if (market == null) return new String[]{"", ""};
        String trimmed = market.trim();
        if ("leitzphone powered by xiaomi".equalsIgnoreCase(trimmed)) {
            return new String[]{"Xiaomi", trimmed};
        }
        String[] parts = trimmed.split("\\s+", 2);
        return parts.length == 2 ? parts : new String[]{trimmed, trimmed};
    }

    static void installCurrentLogo(ClassLoader loader, Class<?> deviceIdentity) {
        try {
            XposedHelpers.findAndHookMethod("Fs.g", loader, "w1", JSONArray.class,
                    XposedHelpers.findClass("Cs.e", loader), XposedHelpers.findClass("Rg.Z", loader),
                    Path.class, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    p.setObjectExtra("logoRowsBefore", ((JSONArray) p.args[0]).length());
                }

                @Override protected void afterHookedMethod(MethodHookParam p) {
                    if (p.hasThrowable()) return;
                    JSONArray rows = (JSONArray) p.args[0];
                    if (Objects.equals(p.getObjectExtra("logoRowsBefore"), rows.length())) return;
                    JSONObject row = rows.optJSONObject(rows.length() - 1);
                    if (row == null || !"logo".equals(row.optString("id"))) return;
                    try {
                        String market = (String) XposedHelpers.getStaticObjectField(deviceIdentity, "h");
                        String[] identity = logoIdentity(market);
                        if (!identity[0].isEmpty() && !identity[1].isEmpty()) {
                            exportLogoRow(p, loader, identity[0], identity[1], market, "Rg.r", "zn.a");
                        }
                    } catch (Throwable failure) {
                        if (reports++ < 8) note("LOGO_EXPORT_FAILED " + failure);
                    }
                }
            });
        } catch (RuntimeException | LinkageError failure) {
            note("LOGO_INSTALL_FAILED " + failure);
        }
    }

    private static void exportLogo(XC_MethodHook.MethodHookParam p, ClassLoader loader) throws Exception {
        if (!"logo".equalsIgnoreCase(String.valueOf(XposedHelpers.callMethod(p.thisObject, "i")))) return;
        Path dir = ((Path)p.args[3]).toAbsolutePath().normalize();
        if ("17 Ultra by Leica".equalsIgnoreCase(name) &&
                (dir.toString().equals("/data/user/0/com.android.camera/files/watermarks/leica/91") ||
                 dir.toString().equals("/data/data/com.android.camera/files/watermarks/leica/91"))) return;
        exportLogoRow(p, loader, brand, name, market, "Gg.s", "cn.b");
    }

    private static synchronized void exportLogoRow(XC_MethodHook.MethodHookParam p, ClassLoader loader,
            String brand, String name, String market, String filesClass, String nativeFilesClass) throws Exception {
        // These identities use an image for the device name in the native template.
        if (!"17 Ultra by Leica".equalsIgnoreCase(name) &&
            !"leitzphone powered by xiaomi".equalsIgnoreCase(name)) return;
        JSONArray rows = (JSONArray)p.args[0];
        if (rows.length() == 0) return;
        JSONObject row = rows.getJSONObject(rows.length() - 1);
        if (!"logo".equals(row.optString("id"))) return;
        Class<?> files = XposedHelpers.findClass(filesClass, loader);
        Map<?,?> binding = (Map<?,?>)XposedHelpers.callStaticMethod(
            files, "j", row.optString("path"));
        if (!"fill".equals(binding.get("pathType")) || !"${logo}".equals(binding.get("path"))) return;
        Path dir = ((Path)p.args[3]).toAbsolutePath().normalize();
        String relative = dir.toString().replaceFirst("^/data/(?:user/0|data)/com\\.android\\.camera/files/watermarks/", "");
        if (relative.equals(dir.toString()) || !relative.matches("[A-Za-z0-9_-]+/[0-9]+")) return;
        JSONObject config = new JSONObject(new String(Files.readAllBytes(dir.resolve("config.json")), StandardCharsets.UTF_8));
        JSONObject metadata = config.getJSONObject("metadata");
        boolean shadow = "in".equalsIgnoreCase(metadata.optString("position"));
        String theme = (String)XposedHelpers.callMethod(p.args[2], "i");
        int index = Integer.parseInt(String.valueOf(binding.get("foreground")));
        if (index < 0 || index > 64) return;
        Object data = XposedHelpers.getObjectField(p.args[1], "a");
        String color = null;
        for (Object item : (List<?>)XposedHelpers.getObjectField(data, "b")) {
            if (!theme.equals(XposedHelpers.getObjectField(item, "a"))) continue;
            List<?> colors = (List<?>)XposedHelpers.getObjectField(item, "h");
            if (index < colors.size()) color = (String)colors.get(index);
            break;
        }
        if (color == null || !color.matches("[A-Za-z0-9]+")) return;
        String asset = "cloud_watermark_material/" + name.toLowerCase(Locale.ROOT).replace(' ', '_')
            + "/" + brand.toLowerCase(Locale.ROOT) + "_" + color + (shadow ? "_shadow" : "") + ".webp";
        Object app = XposedHelpers.callStaticMethod(XposedHelpers.findClass("android.app.ActivityThread", null), "currentApplication");
        android.content.Context context = (android.content.Context)app;
        byte[] bytes;
        try (java.io.InputStream in = context.getAssets().open(asset);
             java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192]; int count;
            while ((count = in.read(buffer)) != -1) {
                if (out.size() + count > 512 * 1024) return;
                out.write(buffer, 0, count);
            }
            bytes = out.toByteArray();
        }
        if (bytes.length == 0) return;
        // Content-addressed names never overwrite resources referenced by queued photos.
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(bytes);
        StringBuilder key = new StringBuilder();
        for (int i=0; i<12; i++) key.append(String.format(Locale.ROOT, "%02x", digest[i] & 255));
        String filename = "identity_" + key + ".webp";
        Path local = dir.resolve(filename);
        if (!Files.isRegularFile(local) || !Arrays.equals(bytes, Files.readAllBytes(local))) Files.write(local, bytes);
        Path nativeDir = Paths.get("/data/vendor/camera/watermarks").resolve(relative);
        Class<?> nativeFiles = XposedHelpers.findClass(nativeFilesClass, loader);
        byte[] readback = (byte[])XposedHelpers.callStaticMethod(nativeFiles, "h", nativeDir.toString(), filename);
        if (!Arrays.equals(bytes, readback)) {
            XposedHelpers.callStaticMethod(files, "d", local, nativeDir.resolve(filename));
            readback = (byte[])XposedHelpers.callStaticMethod(nativeFiles, "h", nativeDir.toString(), filename);
        }
        if (!Arrays.equals(bytes, readback)) throw new java.io.IOException("native logo readback");
        row.put("path", "pathType=direct;path=" + filename);
        if (reports++ < 12) note("LOGO_EXPORTED identity=" + market + " template=" + relative + " color=" + color + " shadow=" + shadow);
    }
}
