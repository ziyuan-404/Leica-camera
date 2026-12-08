package com.android.camera.legendbokehui;

import android.content.Context;
import android.content.res.AssetManager;
import android.content.res.Resources;
import android.graphics.drawable.Drawable;
import android.util.DisplayMetrics;

import java.io.Closeable;
import java.io.File;
import java.io.IOException;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;

/** Opens the exact HK bokeh drawables from a staged, resource-only .ap_ archive. */
public final class LegendBokehResources {
    public static final int DRAWABLE_BOKEH_OFF = 0x7f080b09;
    public static final int DRAWABLE_BOKEH_ON = 0x7f080b0a;

    private LegendBokehResources() {
    }

    /**
     * Opens an archive that the host has already copied to private storage and SHA-verified
     * off the main thread. This method does not copy or hash the archive.
     */
    public static Icons openReadyArchive(Context context, String archivePath) throws IOException {
        if (context == null || archivePath == null) {
            throw new IllegalArgumentException("Context and archive path are required");
        }
        File archive = new File(archivePath);
        if (!archive.isFile() || archive.length() == 0L) {
            throw new IOException("Verified bokeh resource archive is missing or empty");
        }

        AssetManager assets = null;
        try {
            Constructor<AssetManager> constructor = AssetManager.class.getDeclaredConstructor();
            constructor.setAccessible(true);
            assets = constructor.newInstance();
            Method addAssetPath = AssetManager.class.getDeclaredMethod("addAssetPath", String.class);
            addAssetPath.setAccessible(true);
            Object cookie = addAssetPath.invoke(assets, archive.getAbsolutePath());
            if (!(cookie instanceof Integer) || ((Integer) cookie).intValue() == 0) {
                throw new IOException("AssetManager rejected the bokeh resource archive");
            }

            DisplayMetrics metrics = new DisplayMetrics();
            metrics.setTo(context.getResources().getDisplayMetrics());
            Resources resources = new Resources(assets, metrics,
                    context.getResources().getConfiguration());
            Drawable off = resources.getDrawable(DRAWABLE_BOKEH_OFF, null);
            Drawable on = resources.getDrawable(DRAWABLE_BOKEH_ON, null);
            if (off == null || on == null) {
                throw new IOException("HK bokeh icons are absent from the resource archive");
            }
            return new Icons(assets, resources, off, on);
        } catch (IOException exception) {
            closeQuietly(assets);
            throw exception;
        } catch (Exception exception) {
            closeQuietly(assets);
            throw new IOException("Could not load HK bokeh icons from the resource archive", exception);
        }
    }

    private static void closeQuietly(AssetManager assets) {
        if (assets == null) {
            return;
        }
        try {
            assets.close();
        } catch (RuntimeException ignored) {
            // Preserve the original resource-loading exception.
        }
    }

    /** Keep this object alive for as long as its Drawables are in use. */
    public static final class Icons implements Closeable {
        private final AssetManager assets;
        private final Resources resources;
        private final Drawable off;
        private final Drawable on;
        private boolean closed;

        private Icons(AssetManager assets, Resources resources, Drawable off, Drawable on) {
            this.assets = assets;
            this.resources = resources;
            this.off = off;
            this.on = on;
        }

        public Drawable off() {
            return off;
        }

        public Drawable on() {
            return on;
        }

        public Resources resources() {
            return resources;
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            closed = true;
            assets.close();
        }
    }
}
