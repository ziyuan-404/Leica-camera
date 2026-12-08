package com.kobbin.leicaflavor;

import android.content.Context;
import android.content.res.Resources;
import android.content.res.loader.ResourcesLoader;
import android.content.res.loader.ResourcesProvider;
import android.graphics.Canvas;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.DrawableWrapper;
import android.os.ParcelFileDescriptor;
import android.widget.ImageView;
import java.io.File;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.zip.ZipFile;

/** Small resource package built from the original 18 Pro M10R chooser assets. */
final class UltraPickerResources {
    private static final String PACKAGE = "com.kobbin.leica.picker";
    private static final String ASSET = "assets/leica-picker/m10r.apk";
    private static ResourcesLoader loader;

    static synchronized void attach(Context context) throws Exception {
        Resources resources = context.getResources();
        if (loader == null) {
            File cache = File.createTempFile("m10r-picker-", ".apk", context.getCacheDir());
            try {
                try (ZipFile module = new ZipFile(LeicaFlavor.moduleArchivePath);
                     InputStream input = module.getInputStream(module.getEntry(ASSET))) {
                    Files.copy(input, cache.toPath(), StandardCopyOption.REPLACE_EXISTING);
                }
                try (ParcelFileDescriptor fd = ParcelFileDescriptor.open(cache, ParcelFileDescriptor.MODE_READ_ONLY)) {
                    ResourcesLoader picker = new ResourcesLoader();
                    picker.addProvider(ResourcesProvider.loadFromApk(fd));
                    loader = picker;
                }
            } finally {
                Files.deleteIfExists(cache.toPath());
            }
        }
        if (resources.getIdentifier("m10r_name", "string", PACKAGE) == 0) resources.addLoaders(loader);
    }

    static int id(Context context, String name, String type) {
        int id = context.getResources().getIdentifier(name, type, PACKAGE);
        if (id == 0) throw new Resources.NotFoundException(PACKAGE + ":" + type + "/" + name);
        return id;
    }

    static void alignPhoto(ImageView view, int referenceId) {
        Drawable photo = view.getDrawable();
        if (photo == null || photo instanceof PickerPhoto) return;
        Drawable reference = view.getContext().getDrawable(referenceId);
        if (reference == null) return;
        view.setImageDrawable(new PickerPhoto(photo, reference.getIntrinsicWidth(), reference.getIntrinsicHeight()));
    }

    /** Let the camera measure all three cards against the same portrait frame. */
    private static final class PickerPhoto extends DrawableWrapper {
        private final int width;
        private final int height;

        PickerPhoto(Drawable photo, int width, int height) {
            super(photo);
            this.width = width;
            this.height = height;
        }

        @Override public int getIntrinsicWidth() { return width; }
        @Override public int getIntrinsicHeight() { return height; }

        @Override protected void onBoundsChange(Rect bounds) {
            Drawable photo = getDrawable();
            float scale = Math.max(bounds.width() / (float) photo.getIntrinsicWidth(),
                    bounds.height() / (float) photo.getIntrinsicHeight());
            int width = Math.round(photo.getIntrinsicWidth() * scale);
            int height = Math.round(photo.getIntrinsicHeight() * scale);
            int left = bounds.left + (bounds.width() - width) / 2;
            int top = bounds.top + (bounds.height() - height) / 2;
            photo.setBounds(left, top, left + width, top + height);
        }

        @Override public void draw(Canvas canvas) {
            int save = canvas.save();
            canvas.clipRect(getBounds());
            super.draw(canvas);
            canvas.restoreToCount(save);
        }
    }
}
