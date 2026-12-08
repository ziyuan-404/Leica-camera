package com.kobbin.leicaflavor;

import android.content.ContentValues;
import android.content.Context;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;
import android.system.ErrnoException;
import android.system.Os;
import android.util.Log;
import com.kobbin.leicaflavor.compat.XC_MethodHook;
import com.kobbin.leicaflavor.compat.XposedHelpers;
import java.io.File;
import java.io.FileDescriptor;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Map;
import java.util.TreeMap;

/** Expose the capture metadata already written by the DNG encoder to EXIF readers. */
final class RawPhotoExif {
    private static final String TAG = "LeicaRawPhotoExif";
    private static final int EXIF_IFD = 34665;
    private static final int DNG_VERSION = 50706;
    private static final int ENTRY_BYTES = 12;
    private static final long MAX_TIFF_OFFSET = 0xffffffffL;
    private static final ThreadLocal<RawSave> ACTIVE = new ThreadLocal<>();

    private static final class RawSave {
        boolean handled;
    }

    static void install(ClassLoader loader) {
        try {
            // MediaStore scans when IS_PENDING is cleared. At this point both native
            // and DngCreator writers have closed their output.
            XposedHelpers.findAndHookMethod("n7.o", loader, "f", Context.class, Uri.class,
                    ContentValues.class, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    RawSave save = ACTIVE.get();
                    if (save == null || save.handled || !(p.args[1] instanceof Uri uri)
                            || !Integer.valueOf(0).equals(
                                    ((ContentValues) p.args[2]).getAsInteger(MediaStore.MediaColumns.IS_PENDING))) return;
                    try (ParcelFileDescriptor file = ((Context) p.args[0]).getContentResolver()
                            .openFileDescriptor(uri, "rw")) {
                        if (file != null) {
                            addExifDirectory(file.getFileDescriptor());
                            save.handled = true;
                        }
                    } catch (IOException | ErrnoException | RuntimeException failure) {
                        Log.w(TAG, "DNG_MEDIASTORE_EXIF_FAILED", failure);
                    }
                }
            });
            // Direct-file storage reaches this callback before the camera hands off
            // the result. The MediaStore path already handled above skips it.
            XposedHelpers.findAndHookMethod("b2.b", loader, "g", String.class, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    RawSave save = ACTIVE.get();
                    if (save == null || save.handled || !(p.args[0] instanceof String path)
                            || !path.endsWith(".dng")) return;
                    try (ParcelFileDescriptor file = ParcelFileDescriptor.open(
                            new File(path), ParcelFileDescriptor.MODE_READ_WRITE)) {
                        addExifDirectory(file.getFileDescriptor());
                        save.handled = true;
                    } catch (IOException | ErrnoException | RuntimeException failure) {
                        Log.w(TAG, "DNG_FILE_EXIF_FAILED", failure);
                    }
                }
            });
            XposedHelpers.findAndHookMethod("n7.y", loader, "run", new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam p) {
                    p.setObjectExtra("previousRawSave", ACTIVE.get());
                    ACTIVE.set(new RawSave());
                }

                @Override protected void afterHookedMethod(MethodHookParam p) {
                    RawSave previous = (RawSave) p.getObjectExtra("previousRawSave");
                    if (previous == null) ACTIVE.remove();
                    else ACTIVE.set(previous);
                }
            });
            Log.i(TAG, "RAW_EXIF_READY camera=670005000");
        } catch (RuntimeException | LinkageError failure) {
            Log.w(TAG, "RAW_EXIF_INSTALL_FAILED", failure);
        }
    }

    private static void addExifDirectory(FileDescriptor file) throws IOException, ErrnoException {
        long size = Os.fstat(file).st_size;
        if (size < 8 || size > MAX_TIFF_OFFSET) return;
        ByteBuffer header = read(file, 0, 8);
        if (header.get(0) == 'I' && header.get(1) == 'I') header.order(ByteOrder.LITTLE_ENDIAN);
        else if (header.get(0) != 'M' || header.get(1) != 'M') return;
        ByteOrder order = header.order();
        if (header.getShort(2) != 42) return;
        long ifdOffset = Integer.toUnsignedLong(header.getInt(4));
        if (ifdOffset < 8 || ifdOffset > size - 2) return;
        int count = Short.toUnsignedInt(read(file, ifdOffset, 2).order(order).getShort());
        int directoryBytes = count * ENTRY_BYTES + 4;
        if (count > 1024 || ifdOffset + 2 + directoryBytes > size) return;
        ByteBuffer directory = read(file, ifdOffset + 2, directoryBytes).order(order);
        TreeMap<Integer, byte[]> primary = new TreeMap<>();
        for (int i = 0; i < count; i++) {
            int tag = Short.toUnsignedInt(directory.getShort(directory.position()));
            byte[] entry = new byte[ENTRY_BYTES];
            directory.get(entry);
            if (primary.put(tag, entry) != null) return;
        }
        if (!primary.containsKey(DNG_VERSION) || primary.containsKey(EXIF_IFD)) return;

        TreeMap<Integer, byte[]> exif = new TreeMap<>();
        for (int tag : new int[]{33434, 33437, 34855, 36867, 37386, 41989}) {
            byte[] entry = primary.get(tag);
            if (entry == null) continue;
            ByteBuffer field = ByteBuffer.wrap(entry).order(order);
            int type = Short.toUnsignedInt(field.getShort(2));
            long valueCount = Integer.toUnsignedLong(field.getInt(4));
            if (tag == 36867) {
                if (type != 2 || valueCount != 20) continue;
            } else {
                int expectedType = tag == 34855 || tag == 41989 ? 3 : 5;
                if (type != expectedType || valueCount != 1) continue;
            }
            int valueBytes = type == 2 ? 20 : type == 5 ? 8 : 2;
            if (valueBytes > 4) {
                long offset = Integer.toUnsignedLong(field.getInt(8));
                if (offset < 8 || offset > size - valueBytes) continue;
            }
            exif.put(tag, entry);
        }
        if (exif.isEmpty() || (exif.size() == 1 && exif.containsKey(36867))) return;

        // The new directories reference the existing TIFF data at its original offsets.
        // Commit the four-byte header pointer only after the directories are written.
        int padding = (int) (size & 1);
        long exifOffset = size + padding;
        long newPrimary = exifOffset + 6L + ENTRY_BYTES * exif.size();
        int tailLength = padding + 12 + ENTRY_BYTES * (exif.size() + primary.size() + 1);
        if (size + tailLength > MAX_TIFF_OFFSET) return;
        primary.put(EXIF_IFD, ByteBuffer.allocate(ENTRY_BYTES).order(order)
                .putShort((short) EXIF_IFD).putShort((short) 4).putInt(1).putInt((int) exifOffset).array());
        ByteBuffer tail = ByteBuffer.allocate(tailLength).order(order).position(padding);
        putDirectory(tail, exif, 0);
        putDirectory(tail, primary, directory.getInt());
        boolean updatingHeader = false;
        try {
            write(file, size, tail.array());
            updatingHeader = true;
            write(file, 4, ByteBuffer.allocate(4).order(order).putInt((int) newPrimary).array());
        } catch (IOException | ErrnoException failure) {
            try {
                if (updatingHeader) {
                    write(file, 4, ByteBuffer.allocate(4).order(order).putInt((int) ifdOffset).array());
                }
                Os.ftruncate(file, size);
            } catch (IOException | ErrnoException rollback) {
                failure.addSuppressed(rollback);
            }
            throw failure;
        }
        Log.i(TAG, "DNG_EXIF_WRITTEN fields=" + exif.keySet());
    }

    private static void putDirectory(ByteBuffer buffer, Map<Integer, byte[]> entries, int next) {
        buffer.putShort((short) entries.size());
        for (byte[] entry : entries.values()) buffer.put(entry);
        buffer.putInt(next);
    }

    private static ByteBuffer read(FileDescriptor file, long offset, int length) throws IOException, ErrnoException {
        byte[] bytes = new byte[length];
        int read = 0;
        while (read < bytes.length) {
            int count = Os.pread(file, bytes, read, bytes.length - read, offset + read);
            if (count <= 0) throw new IOException("Incomplete DNG directory");
            read += count;
        }
        return ByteBuffer.wrap(bytes);
    }

    private static void write(FileDescriptor file, long offset, byte[] bytes) throws IOException, ErrnoException {
        int written = 0;
        while (written < bytes.length) {
            int count = Os.pwrite(file, bytes, written, bytes.length - written, offset + written);
            if (count <= 0) throw new IOException("Incomplete DNG metadata write");
            written += count;
        }
    }
}
