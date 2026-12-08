package com.kobbin.leicaflavor;

import android.content.Context;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import android.os.Process;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import java.io.File;
import java.io.FileDescriptor;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.IOException;
import java.lang.ref.WeakReference;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.Enumeration;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/**
 * Materializes the exact R4 six-member standalone resource package from this module APK.
 * The final archive is created with O_EXCL in Camera's setgid cache directory;
 * only a fully read-back-verified archive with its last-written ready manifest
 * is passed to the R4 six-member snapshot carrier. This class never installs hooks.
 */
final class M10RResourceArchiveBootstrap {
    private static final String TAG = "LeicaFlavor";
    private static final String CAMERA_PACKAGE = "com.android.camera";
    private static final String CAMERA_ACTIVITY = "com.android.camera.Camera";
    private static final String ASSET_ENTRY = "assets/m10r-legendary/r4-bottom-resource-container.zip";
    private static final String ARCHIVE_NAME = ".carrier-17u-selector328-resources.zip";
    private static final String READY_NAME = ARCHIVE_NAME + ".ready";
    private static final String READY_PREFIX = "m10r-r4-bottom-archive-ready-v1\n";
    private static final int CAMERA_CACHE_MODE = 02771;
    private static final long ARCHIVE_SIZE = 96460666L;
    private static final String ARCHIVE_SHA = "ad227a08ac54737652257a47c250de539b728fb26062ad096dec9be9b862ce53";
    private static final Object LOCK = new Object();
    private static final ExecutorService WORKER = Executors.newSingleThreadExecutor(r -> {
        Thread thread = new Thread(r, "Leica-M10R-R4-bottom-archive-prepare");
        thread.setDaemon(true);
        return thread;
    });
    private static volatile Snapshot ready;
    private static volatile long lifecycleEpoch;
    private static boolean workerRunning;
    private static long workerEpoch;
    private static Runnable waitingPicker;
    private static WeakReference<Context> workerContext = new WeakReference<>(null);
    private static WeakReference<ClassLoader> workerLoader = new WeakReference<>(null);

    private M10RResourceArchiveBootstrap() {}

    static String assetEntryName() { return ASSET_ENTRY; }
    static String archiveName() { return ARCHIVE_NAME; }
    static String archiveSha256() { return ARCHIVE_SHA; }
    static long archiveSize() { return ARCHIVE_SIZE; }
    static String readyName() { return READY_NAME; }

    static boolean validAssetEntry(ZipEntry entry) {
        return entry != null && !entry.isDirectory() && entry.getMethod() == ZipEntry.STORED
                && entry.getSize() == ARCHIVE_SIZE;
    }

    static boolean validModuleArchivePath(String path) {
        return path != null && !path.isEmpty() && new File(path).isAbsolute();
    }

    /** The module source must be the exact APK path exposed by Xposed and its defining loader. */
    static boolean moduleSourceMatches(String path, ClassLoader moduleLoader) {
        if (!validModuleArchivePath(path) || moduleLoader == null) return false;
        try {
            File archive = new File(path);
            String canonical = archive.getCanonicalPath();
            return archive.getAbsolutePath().equals(canonical) && archive.isFile() && archive.canRead()
                    && !Files.isSymbolicLink(archive.toPath())
                    && Files.isRegularFile(archive.toPath(), java.nio.file.LinkOption.NOFOLLOW_LINKS)
                    && moduleLoader.toString().contains(canonical);
        } catch (Throwable ignored) { return false; }
    }

    static boolean wellFormedResourceIdentity(String value) {
        return M10RResourceCarrier.validResourceArchiveIdentity(value);
    }

    static String readyManifest(String identity) {
        if (!wellFormedResourceIdentity(identity)) throw new IllegalArgumentException("invalid archive identity");
        return READY_PREFIX + "name=" + ARCHIVE_NAME + "\nsha256=" + ARCHIVE_SHA
                + "\nidentity=" + identity + "\n";
    }

    static boolean readyManifestMatches(String bytes, String identity) {
        return bytes != null && wellFormedResourceIdentity(identity)
                && readyManifest(identity).equals(bytes);
    }

    /** Pure gate used by host fault tests: cleanup is authorized only for a captured exact inode. */
    static boolean cleanupIdentityAllowed(boolean captured, boolean sameDeviceInode,
            boolean sameOwnerGroup, boolean sameContext, boolean regularSingleLink) {
        return captured && sameDeviceInode && sameOwnerGroup && sameContext && regularSingleLink;
    }

    /** Cheap main-thread check of a snapshot already fully hashed by the worker. */
    static ResourceArchive readyArchive(Context context, String moduleArchivePath, ClassLoader cameraLoader) {
        if (!cameraOwnerValid(context, cameraLoader)
                || !moduleSourceMatches(moduleArchivePath, M10RLegendStylePanel.class.getClassLoader())) return null;
        Snapshot snapshot;
        synchronized (LOCK) { snapshot = ready; }
        if (snapshot == null || !snapshot.isBoundTo(context, cameraLoader)) return null;
        try {
            ModuleIdentity moduleNow = moduleIdentity(moduleArchivePath);
            if (!snapshot.modulePath.equals(moduleNow.canonicalPath)
                    || !snapshot.moduleIdentity.same(moduleNow))
                throw new SecurityException("module APK identity changed after R4 six-member asset verification");
            Owner owner = owner(context);
            String archiveIdentity = verifyArchiveMetadata(snapshot.archive, owner,
                    snapshot.archiveFileIdentity, false);
            if (!snapshot.archiveIdentity.equals(archiveIdentity))
                throw new SecurityException("R4 six-member archive metadata changed after ready snapshot");
            verifyMarker(snapshot.marker, owner, snapshot.markerIdentity, readyManifest(snapshot.archiveIdentity));
            return new ResourceArchive(snapshot.archive, snapshot.archiveIdentity, snapshot.moduleIdentity);
        } catch (Throwable error) {
            synchronized (LOCK) { if (ready == snapshot) ready = null; }
            Log.w(TAG, "M10R R4 six-member archive snapshot invalidated: " + error.getClass().getSimpleName());
            return null;
        }
    }

    /** Starts one bounded background verify/copy transaction; an existing partial is preserved. */
    static void prepareAsync(Context context, String moduleArchivePath, ClassLoader cameraLoader) {
        prepareAsync(context, moduleArchivePath, cameraLoader, null);
    }

    static void prepareAsync(Context context, String moduleArchivePath, ClassLoader cameraLoader, Runnable handoff) {
        if (!cameraOwnerValid(context, cameraLoader)) {
            Log.w(TAG, "M10R R4 six-member archive unavailable: exact Camera cache owner guard failed");
            return;
        }
        if (!moduleSourceMatches(moduleArchivePath, M10RLegendStylePanel.class.getClassLoader())) {
            Log.w(TAG, "M10R R4 six-member archive unavailable: exact defining module APK source guard failed");
            return;
        }
        ResourceArchive cached = readyArchive(context, moduleArchivePath, cameraLoader);
        if (cached != null) {
            if (handoff != null) {
                new Handler(Looper.getMainLooper()).post(
                        () -> M10RLegendStylePanel.onResourceArchiveReady(context, cameraLoader, moduleArchivePath));
            } else M10RResourceCarrier.prepareAsync(context, cached.path.getAbsolutePath(), ARCHIVE_SHA,
                    cached.identity, cameraLoader);
            return;
        }
        final long requestEpoch;
        synchronized (LOCK) {
            if (workerRunning) {
                if (handoff != null && (workerEpoch != lifecycleEpoch || workerContext.get() != context
                        || workerLoader.get() != cameraLoader)) waitingPicker = handoff;
                return;
            }
            workerRunning = true;
            requestEpoch = workerEpoch = lifecycleEpoch;
            workerContext = new WeakReference<>(context);
            workerLoader = new WeakReference<>(cameraLoader);
        }
        final String modulePath = moduleArchivePath;
        WORKER.execute(() -> {
            try {
                ResourceArchive output = materialize(context, modulePath, cameraLoader);
                Snapshot snapshot = new Snapshot(output.path, output.identity, output.moduleIdentity,
                        modulePath, context, cameraLoader);
                synchronized (LOCK) {
                    if (requestEpoch == lifecycleEpoch && workerContext.get() == context
                            && workerLoader.get() == cameraLoader) ready = snapshot;
                }
                if (requestEpoch == lifecycleEpoch && workerContext.get() == context
                        && workerLoader.get() == cameraLoader) {
                    new Handler(Looper.getMainLooper()).post(() -> {
                        synchronized (LOCK) {
                            if (requestEpoch != lifecycleEpoch || ready != snapshot
                                    || !snapshot.isBoundTo(context, cameraLoader)) return;
                        }
                        if (context instanceof android.app.Activity) {
                            android.app.Activity activity = (android.app.Activity) context;
                            if (activity.isFinishing() || activity.isDestroyed()) return;
                        }
                        M10RLegendStylePanel.onResourceArchiveReady(context, cameraLoader, modulePath);
                    });
                } else Log.i(TAG, "M10R R4 six-member archive verified after Activity/loader invalidation; next tagged picker rebinds it");
            } catch (Throwable error) {
                Log.w(TAG, "M10R R4 six-member archive preparation failed closed: " + error.getClass().getSimpleName());
            } finally {
                Runnable waiting;
                synchronized (LOCK) {
                    workerRunning = false;
                    workerContext = new WeakReference<>(null);
                    workerLoader = new WeakReference<>(null);
                    waiting = waitingPicker;
                    waitingPicker = null;
                }
                if (waiting != null) new Handler(Looper.getMainLooper()).post(waiting);
            }
        });
    }

    /** Drops only this Activity/loader's memory snapshot; verified cache files are never broadly deleted. */
    static void invalidate(Context context, ClassLoader cameraLoader) {
        synchronized (LOCK) {
            boolean snapshotBound = ready != null && ready.isBoundTo(context, cameraLoader);
            boolean workerBound = workerRunning && workerContext.get() == context && workerLoader.get() == cameraLoader;
            if (snapshotBound || workerBound) {
                lifecycleEpoch++;
                ready = null;
            }
        }
    }

    static boolean workerIdle() { synchronized (LOCK) { return !workerRunning; } }

    private static ResourceArchive materialize(Context context, String moduleArchivePath,
            ClassLoader cameraLoader) throws Exception {
        if (!cameraOwnerValid(context, cameraLoader)
                || !moduleSourceMatches(moduleArchivePath, M10RLegendStylePanel.class.getClassLoader()))
            throw new SecurityException("Camera or defining module source changed before asset extraction");
        Owner owner = owner(context);
        File contextCache = context.getCacheDir().getAbsoluteFile();
        File archive = new File(contextCache, ARCHIVE_NAME);
        File marker = new File(contextCache, READY_NAME);
        File canonicalCache = M10RResourceCarrier.checkedCacheDirectory(context);
        verifyCacheChild(contextCache, canonicalCache, archive, ARCHIVE_NAME);
        verifyCacheChild(contextCache, canonicalCache, marker, READY_NAME);

        StructStat archiveStat = statOrNull(archive);
        StructStat markerStat = statOrNull(marker);
        if (archiveStat == null && markerStat != null) {
            Log.w(TAG, "M10R R4 six-member archive missing; ready marker preserved");
            throw new SecurityException("Ready marker without archive");
        }
        if (archiveStat != null) {
            Identity archiveIdentity = identity(archiveStat);
            String identity;
            try {
                identity = verifyArchiveMetadata(archive, owner, archiveIdentity, true);
            } catch (Exception error) {
                if (markerStat == null) Log.w(TAG, "M10R R4 orphan archive failed verification; preserved");
                throw error;
            }
            if (markerStat != null) verifyMarker(marker, owner, identity(markerStat), readyManifest(identity));
            ModuleIdentity module = verifyModuleAndAssetContainer(moduleArchivePath);
            if (markerStat == null) {
                Identity[] created = new Identity[1];
                try {
                    verifyModuleStable(moduleArchivePath, module);
                    if (!cameraOwnerValid(context, cameraLoader)
                            || !identity.equals(verifyArchiveMetadata(archive, owner, archiveIdentity, false)))
                        throw new SecurityException("Verified archive changed before marker recovery");
                    writeMarker(marker, readyManifest(identity).getBytes("UTF-8"), owner, created);
                    verifyModuleStable(moduleArchivePath, module);
                    if (!identity.equals(verifyArchiveMetadata(archive, owner, archiveIdentity, false)))
                        throw new SecurityException("Verified archive changed during marker recovery");
                    Log.i(TAG, "M10R R4 recovered ready marker for verified cache archive");
                } catch (Exception error) {
                    cleanupOwned(marker, created[0], owner, 4096);
                    throw error;
                }
            }
            return new ResourceArchive(archive, identity, module);
        }

        ModuleIdentity moduleBefore = verifyModuleAndAssetContainer(moduleArchivePath);
        ZipEntry entry;
        try (ZipFile module = new ZipFile(moduleArchivePath)) {
            entry = findUniqueAsset(module);
            try (InputStream input = module.getInputStream(entry)) {
                Identity[] created = new Identity[1];
                writeArchive(archive, input, owner, created);
                String identity = verifyArchiveMetadata(archive, owner, created[0], true);
                byte[] readyBytes = readyManifest(identity).getBytes("UTF-8");
                Identity[] markerIdentity = new Identity[1];
                try {
                    writeMarker(marker, readyBytes, owner, markerIdentity);
                    verifyMarker(marker, owner, markerIdentity[0], new String(readyBytes, "UTF-8"));
                    verifyModuleStable(moduleArchivePath, moduleBefore);
                    if (!cameraOwnerValid(context, cameraLoader))
                        throw new SecurityException("Camera Activity/loader changed before archive ready commit");
                    fsyncDirectory(contextCache);
                    return new ResourceArchive(archive, identity, moduleBefore);
                } catch (Throwable failure) {
                    cleanupOwned(marker, markerIdentity[0], owner, 4096);
                    cleanupOwned(archive, created[0], owner, ARCHIVE_SIZE);
                    if (failure instanceof Exception) throw (Exception)failure;
                    throw new RuntimeException(failure);
                }
            }
        }
    }

    private static ZipEntry findUniqueAsset(ZipFile module) throws Exception {
        ZipEntry found = null;
        Enumeration<? extends ZipEntry> entries = module.entries();
        while (entries.hasMoreElements()) {
            ZipEntry entry = entries.nextElement();
            if (!ASSET_ENTRY.equals(entry.getName())) continue;
            if (found != null) throw new SecurityException("Duplicate R4 six-member resource package entry in module APK");
            found = entry;
        }
        if (!validAssetEntry(found))
            throw new SecurityException("R4 six-member package asset must be one exact STORED ZIP entry");
        return found;
    }

    private static void verifyCacheChild(File contextCache, File canonicalCache, File file, String name)
            throws Exception {
        if (!file.isAbsolute() || !name.equals(file.getName())
                || !new File(contextCache, name).getAbsoluteFile().equals(file.getAbsoluteFile())
                || Files.isSymbolicLink(file.toPath())
                || !canonicalCache.equals(file.getCanonicalFile().getParentFile())
                || !name.equals(file.getCanonicalFile().getName()))
            throw new SecurityException("R4 six-member archive path is not the exact canonical Camera-cache child");
    }

    private static boolean cameraOwnerValid(Context context, ClassLoader cameraLoader) {
        if (context == null || cameraLoader == null) return false;
        try {
            return CAMERA_PACKAGE.equals(context.getPackageName())
                    && CAMERA_ACTIVITY.equals(context.getClass().getName())
                    && context.getClass().getClassLoader() == cameraLoader
                    && owner(context) != null;
        } catch (Throwable ignored) { return false; }
    }

    private static Owner owner(Context context) throws Exception {
        File cache = context.getCacheDir().getAbsoluteFile();
        File canonical = M10RResourceCarrier.checkedCacheDirectory(context);
        StructStat stat = Os.lstat(cache.getAbsolutePath());
        StructStat canonicalStat = Os.lstat(canonical.getAbsolutePath());
        long uid = Process.myUid();
        if (!isDirectory(stat) || stat.st_uid != uid || Os.getegid() != uid
                || !M10RResourceCarrier.validCameraCacheOwner(uid, stat.st_gid)
                || (stat.st_mode & 07777) != CAMERA_CACHE_MODE
                || stat.st_dev != canonicalStat.st_dev || stat.st_ino != canonicalStat.st_ino)
            throw new SecurityException("Camera cache owner/group/mode/identity contract mismatch");
        byte[] contextBytes = Os.getxattr(cache.getAbsolutePath(), "security.selinux");
        if (!M10RResourceCarrier.validCameraCacheContext(normalizeContext(contextBytes)))
            throw new SecurityException("Camera cache SELinux context is not an app data label");
        return new Owner(stat.st_uid, stat.st_gid, contextBytes);
    }

    private static ModuleIdentity verifyModuleAndAssetContainer(String path) throws Exception {
        ModuleIdentity before = moduleIdentity(path);
        try (ZipFile module = new ZipFile(path)) {
            ZipEntry entry = findUniqueAsset(module);
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            long count = 0;
            try (InputStream input = module.getInputStream(entry)) {
                byte[] buffer = new byte[65536];
                for (int read; (read = input.read(buffer)) != -1;) {
                    count += read;
                    if (count > ARCHIVE_SIZE) throw new SecurityException("R4 six-member package asset exceeds pinned size");
                    digest.update(buffer, 0, read);
                }
            }
            if (count != ARCHIVE_SIZE || !ARCHIVE_SHA.equals(hex(digest.digest())))
                throw new SecurityException("module APK embedded R4 six-member package differs from the tested source");
        }
        verifyModuleStable(path, before);
        return before;
    }

    private static ModuleIdentity moduleIdentity(String path) throws Exception {
        ClassLoader moduleLoader = M10RLegendStylePanel.class.getClassLoader();
        if (!moduleSourceMatches(path, moduleLoader))
            throw new SecurityException("Xposed module path and actual defining loader do not identify one APK");
        File archive = new File(path);
        StructStat stat = Os.lstat(path);
        if (Files.isSymbolicLink(archive.toPath()) || !archive.isFile() || !archive.canRead() || !isRegular(stat))
            throw new SecurityException("Xposed module APK is not a readable canonical regular file");
        return new ModuleIdentity(archive.getCanonicalPath(), stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime);
    }

    private static void verifyModuleStable(String path, ModuleIdentity expected) throws Exception {
        ModuleIdentity now = moduleIdentity(path);
        if (!expected.same(now)) throw new SecurityException("Xposed module APK changed during archive extraction");
    }

    private static void writeArchive(File target, InputStream input, Owner owner, Identity[] createdOut)
            throws Exception {
        FileDescriptor descriptor = Os.open(target.getAbsolutePath(),
                OsConstants.O_WRONLY | OsConstants.O_CREAT | OsConstants.O_EXCL
                        | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0600);
        Identity created = identity(Os.fstat(descriptor));
        createdOut[0] = created;
        try {
            verifyFileStat(target, Os.fstat(descriptor), created, owner, 0600, 0);
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            long count = 0;
            byte[] buffer = new byte[65536];
            try (FileOutputStream output = new FileOutputStream(descriptor)) {
                for (int read; (read = input.read(buffer)) != -1;) {
                    count += read;
                    if (count > ARCHIVE_SIZE) throw new SecurityException("R4 six-member package asset exceeds pinned size");
                    digest.update(buffer, 0, read);
                    output.write(buffer, 0, read);
                }
                output.flush();
                output.getFD().sync();
            }
            if (count != ARCHIVE_SIZE || !ARCHIVE_SHA.equals(hex(digest.digest())))
                throw new SecurityException("R4 six-member package bytes differ from the tested SHA");
            Os.chmod(target.getAbsolutePath(), 0444);
            outputSyncMetadata(target);
            verifyArchiveMetadata(target, owner, created, true);
            fsyncDirectory(target.getParentFile());
        } catch (Throwable failure) {
            cleanupOwned(target, created, owner, ARCHIVE_SIZE);
            if (failure instanceof Exception) throw (Exception)failure;
            throw new RuntimeException(failure);
        }
    }

    private static void writeMarker(File target, byte[] bytes, Owner owner, Identity[] createdOut)
            throws Exception {
        FileDescriptor descriptor = Os.open(target.getAbsolutePath(),
                OsConstants.O_WRONLY | OsConstants.O_CREAT | OsConstants.O_EXCL
                        | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0600);
        Identity created = identity(Os.fstat(descriptor));
        createdOut[0] = created;
        try (FileOutputStream output = new FileOutputStream(descriptor)) {
            verifyFileStat(target, Os.fstat(descriptor), created, owner, 0600, 0);
            output.write(bytes);
            output.flush();
            output.getFD().sync();
            Os.chmod(target.getAbsolutePath(), 0444);
            outputSyncMetadata(target);
            verifyMarker(target, owner, created, new String(bytes, "UTF-8"));
            fsyncDirectory(target.getParentFile());
        } catch (Throwable failure) {
            cleanupOwned(target, created, owner, 4096);
            if (failure instanceof Exception) throw (Exception)failure;
            throw new RuntimeException(failure);
        }
    }

    private static String verifyArchiveMetadata(File archive, Owner owner, Identity expected, boolean hash)
            throws Exception {
        StructStat before = Os.lstat(archive.getAbsolutePath());
        verifyFileStat(archive, before, expected, owner, 0444, ARCHIVE_SIZE);
        if (hash) {
            FileDescriptor descriptor = Os.open(archive.getAbsolutePath(),
                    OsConstants.O_RDONLY | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0);
            try {
                StructStat opened = Os.fstat(descriptor);
                verifyFileStat(archive, opened, identity(before), owner, 0444, ARCHIVE_SIZE);
                MessageDigest digest = MessageDigest.getInstance("SHA-256");
                try (InputStream input = new FileInputStream(descriptor)) {
                    byte[] buffer = new byte[65536];
                    for (int read; (read = input.read(buffer)) != -1;) digest.update(buffer, 0, read);
                }
                if (!ARCHIVE_SHA.equals(hex(digest.digest())))
                    throw new SecurityException("Cached R4 six-member archive SHA mismatch");
            } finally { try { Os.close(descriptor); } catch (Throwable ignored) {} }
        }
        StructStat after = Os.lstat(archive.getAbsolutePath());
        verifyFileStat(archive, after, identity(before), owner, 0444, ARCHIVE_SIZE);
        return M10RResourceCarrier.resourceArchiveIdentity(archive);
    }

    private static void verifyMarker(File marker, Owner owner, Identity expected, String expectedText)
            throws Exception {
        byte[] expectedBytes = expectedText.getBytes("UTF-8");
        StructStat before = Os.lstat(marker.getAbsolutePath());
        verifyFileStat(marker, before, expected, owner, 0444, expectedBytes.length);
        FileDescriptor descriptor = Os.open(marker.getAbsolutePath(),
                OsConstants.O_RDONLY | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0);
        try {
            StructStat opened = Os.fstat(descriptor);
            verifyFileStat(marker, opened, identity(before), owner, 0444, expectedBytes.length);
            byte[] actual = new byte[expectedBytes.length];
            try (FileInputStream input = new FileInputStream(descriptor)) {
                int offset = 0;
                while (offset < actual.length) {
                    int count = input.read(actual, offset, actual.length - offset);
                    if (count < 0) throw new SecurityException("R4 six-member ready manifest truncated");
                    offset += count;
                }
                if (input.read() != -1) throw new SecurityException("R4 six-member ready manifest grew during read");
            }
            if (!MessageDigest.isEqual(expectedBytes, actual))
                throw new SecurityException("R4 six-member ready manifest content mismatch");
        } finally { try { Os.close(descriptor); } catch (Throwable ignored) {} }
        StructStat after = Os.lstat(marker.getAbsolutePath());
        verifyFileStat(marker, after, identity(before), owner, 0444, expectedBytes.length);
    }

    private static byte[] readContext(File path, Owner owner) throws Exception {
        byte[] context = Os.getxattr(path.getAbsolutePath(), "security.selinux");
        if (context == null || !MessageDigest.isEqual(owner.context, context))
            throw new SecurityException("R4 six-member cache child SELinux context mismatch: " + path.getName());
        return context;
    }

    private static void verifyFileStat(File path, StructStat stat, Identity expected, Owner owner,
            int mode, long size) throws Exception {
        if (Files.isSymbolicLink(path.toPath()) || !isRegular(stat)
                || stat.st_uid != owner.uid || stat.st_gid != owner.gid
                || (stat.st_mode & 07777) != mode || stat.st_size != size || stat.st_nlink != 1)
            throw new SecurityException("R4 six-member cache child owner/group/mode/size/link contract mismatch: " + path.getName());
        if (expected != null && !expected.same(identity(stat)))
            throw new SecurityException("R4 six-member cache child device/inode changed: " + path.getName());
        readContext(path, owner);
    }

    private static void cleanupOwned(File path, Identity expected, Owner owner, long maxSize) {
        if (path == null || expected == null) return;
        try {
            StructStat stat = Os.lstat(path.getAbsolutePath());
            boolean identityMatches = expected.same(identity(stat));
            boolean ownerMatches = stat.st_uid == expected.uid && stat.st_gid == expected.gid
                    && stat.st_uid == owner.uid && stat.st_gid == owner.gid;
            boolean contextMatches = MessageDigest.isEqual(owner.context,
                    Os.getxattr(path.getAbsolutePath(), "security.selinux"));
            boolean fileShape = isRegular(stat) && stat.st_nlink == 1 && stat.st_size <= maxSize
                    && ((stat.st_mode & 07777) == 0600 || (stat.st_mode & 07777) == 0444);
            if (!cleanupIdentityAllowed(true, identityMatches, ownerMatches, contextMatches, fileShape)) return;
            Os.remove(path.getAbsolutePath());
            fsyncDirectory(path.getParentFile());
        } catch (Throwable ignored) { /* Preserve any uncertain object for identity review. */ }
    }

    private static Identity identity(StructStat stat) {
        return new Identity(stat.st_dev, stat.st_ino, stat.st_uid, stat.st_gid);
    }
    private static StructStat statOrNull(File file) throws ErrnoException {
        try { return Os.lstat(file.getAbsolutePath()); }
        catch (ErrnoException error) {
            if (error.errno == OsConstants.ENOENT) return null;
            throw error;
        }
    }
    private static boolean isDirectory(StructStat stat) {
        return (stat.st_mode & OsConstants.S_IFMT) == OsConstants.S_IFDIR;
    }
    private static boolean isRegular(StructStat stat) {
        return (stat.st_mode & OsConstants.S_IFMT) == OsConstants.S_IFREG;
    }
    private static void outputSyncMetadata(File path) throws ErrnoException {
        FileDescriptor descriptor = Os.open(path.getAbsolutePath(), OsConstants.O_RDONLY | OsConstants.O_CLOEXEC, 0);
        try { Os.fsync(descriptor); } finally { Os.close(descriptor); }
    }
    private static void fsyncDirectory(File path) throws ErrnoException {
        FileDescriptor descriptor = Os.open(path.getAbsolutePath(),
                OsConstants.O_RDONLY | OsConstants.O_NOFOLLOW | OsConstants.O_CLOEXEC, 0);
        try { Os.fsync(descriptor); } finally { Os.close(descriptor); }
    }
    private static String normalizeContext(byte[] bytes) throws Exception {
        if (bytes == null || bytes.length == 0) throw new SecurityException("SELinux context missing");
        String text = new String(bytes, "UTF-8");
        int nuls = 0;
        for (int i = 0; i < text.length(); i++) if (text.charAt(i) == '\0') nuls++;
        if (nuls == 1 && text.endsWith("\0")) text = text.substring(0, text.length() - 1);
        else if (nuls != 0) throw new SecurityException("SELinux context contains embedded/multiple NUL");
        return text;
    }
    private static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) out.append(String.format(Locale.ROOT, "%02x", value & 255));
        return out.toString();
    }

    static final class ResourceArchive {
        final File path;
        final String identity;
        final ModuleIdentity moduleIdentity;
        ResourceArchive(File path, String identity, ModuleIdentity moduleIdentity) {
            this.path = path; this.identity = identity; this.moduleIdentity = moduleIdentity;
        }
    }
    private static final class Snapshot {
        final File archive, marker;
        final String archiveIdentity;
        final Identity archiveFileIdentity, markerIdentity;
        final String modulePath;
        final ModuleIdentity moduleIdentity;
        final WeakReference<Context> context;
        final WeakReference<ClassLoader> loader;
        Snapshot(File archive, String archiveIdentity, ModuleIdentity moduleIdentity,
                String modulePath, Context context, ClassLoader loader) throws Exception {
            this.archive = archive;
            this.marker = new File(archive.getParentFile(), READY_NAME);
            this.archiveIdentity = archiveIdentity;
            this.moduleIdentity = moduleIdentity;
            this.modulePath = new File(modulePath).getCanonicalPath();
            this.archiveFileIdentity = identity(Os.lstat(archive.getAbsolutePath()));
            this.markerIdentity = identity(Os.lstat(marker.getAbsolutePath()));
            this.context = new WeakReference<>(context);
            this.loader = new WeakReference<>(loader);
        }
        boolean isBoundTo(Context candidate, ClassLoader candidateLoader) {
            return candidate != null && candidateLoader != null && context.get() == candidate
                    && loader.get() == candidateLoader && candidate.getClass().getClassLoader() == candidateLoader;
        }
    }
    private static final class Owner {
        final long uid, gid;
        final byte[] context;
        Owner(long uid, long gid, byte[] context) {
            this.uid = uid; this.gid = gid; this.context = context.clone();
        }
    }
    private static final class Identity {
        final long device, inode, uid, gid;
        Identity(long device, long inode, long uid, long gid) {
            this.device=device; this.inode=inode; this.uid=uid; this.gid=gid;
        }
        boolean same(Identity other) {
            return other != null && device == other.device && inode == other.inode
                    && uid == other.uid && gid == other.gid;
        }
    }
    private static final class ModuleIdentity {
        final String canonicalPath;
        final long device, inode, size, mtime;
        ModuleIdentity(String canonicalPath, long device, long inode, long size, long mtime) {
            this.canonicalPath=canonicalPath;
            this.device=device; this.inode=inode; this.size=size; this.mtime=mtime;
        }
        boolean same(ModuleIdentity other) {
            return other != null && canonicalPath.equals(other.canonicalPath)
                    && device == other.device && inode == other.inode
                    && size == other.size && mtime == other.mtime;
        }
    }
}
