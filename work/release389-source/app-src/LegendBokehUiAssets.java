package com.kobbin.leicaflavor;

import android.content.Context;
import com.android.camera.legendbokehui.LegendBokehResources;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.zip.ZipFile;
import java.util.zip.ZipEntry;

/** Loads only the verified original 18P bokeh vectors, without OEM code. */
final class LegendBokehUiAssets {
    static final String ENTRY = "assets/legend-bokeh/bokeh-ui.ap_";
    static final String SHA = "97cf740e3391a146d824c8b225236936e9afcaa1e1f94b8e4312e97c33e2b0c3";
    static final long SIZE = 24270288L;
    private static volatile LegendBokehResources.Icons ready;
    private static boolean started;
    static LegendBokehResources.Icons ready() { return ready; }
    static synchronized void prepare(Context context, String modulePath, Runnable onReady) {
        if (started || context == null || modulePath == null) return;
        started = true;
        final Context app = context.getApplicationContext();
        Thread worker = new Thread(() -> {
            File temporary = null;
            try {
                File target = new File(app.getCacheDir(), "bokeh-ui-" + SHA + ".ap_");
                if (Files.isSymbolicLink(target.toPath())) throw new IllegalStateException("Resource cache symlink");
                if (!target.exists()) {
                    temporary = File.createTempFile("bokeh-ui-", ".tmp", app.getCacheDir());
                    try (ZipFile zip = new ZipFile(modulePath)) {
                        ZipEntry entry = zip.getEntry(ENTRY);
                        if (entry == null || entry.isDirectory() || entry.getSize() != SIZE)
                            throw new IllegalStateException("Resource asset size mismatch");
                        try (InputStream in = zip.getInputStream(entry); FileOutputStream out = new FileOutputStream(temporary)) {
                            byte[] buffer = new byte[32768]; long total = 0; int count;
                            while ((count = in.read(buffer)) != -1) {
                                total += count;
                                if (total > SIZE) throw new IllegalStateException("Resource asset exceeds size");
                                out.write(buffer, 0, count);
                            }
                            out.getFD().sync();
                        }
                    }
                    verify(temporary);
                    if (!temporary.renameTo(target)) throw new IllegalStateException("Resource cache rename failed");
                    temporary = null;
                }
                verify(target);
                ready = LegendBokehResources.openReadyArchive(app, target.getAbsolutePath());
                if (onReady != null) new android.os.Handler(android.os.Looper.getMainLooper()).post(onReady);
            } catch (Throwable error) {
                android.util.Log.e("LeicaFlavor", "18P bokeh resources unavailable", error);
            } finally {
                if (temporary != null) temporary.delete();
            }
        }, "Leica-Bokeh-UI-resources");
        worker.setDaemon(true); worker.start();
    }
    private static void verify(File file) throws Exception {
        if (Files.isSymbolicLink(file.toPath()) || !file.isFile() || file.length() != SIZE)
            throw new IllegalStateException("Resource cache size mismatch");
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new FileInputStream(file)) {
            byte[] bytes = new byte[32768]; int count;
            while ((count = in.read(bytes)) != -1) digest.update(bytes, 0, count);
        }
        StringBuilder hex = new StringBuilder();
        for (byte b : digest.digest()) hex.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
        if (!SHA.equals(hex.toString())) throw new IllegalStateException("Resource cache digest mismatch");
    }
}
