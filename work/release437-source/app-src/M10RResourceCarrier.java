package com.kobbin.leicaflavor;

import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import android.os.Process;
import android.os.Handler;
import android.os.Looper;
import android.content.Context;
import android.util.Log;
import java.io.File;
import java.io.FileDescriptor;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.security.MessageDigest;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Enumeration;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import java.lang.ref.WeakReference;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/**
 * Candidate-only deployment for the T24 original HK resource carrier.
 * Extraction is lazy, off-main-thread, Camera-cache scoped, no-clobber, and hash pinned.
 */
public final class M10RResourceCarrier {
    private static final String TAG = "LeicaFlavor";
    private static final String CAMERA_PACKAGE = "com.android.camera";
    private static final String CAMERA_ACTIVITY = "com.android.camera.Camera";
    private static final String CACHE_DIR = "leica-m10r-17u-selector328";
    private static final String RESOURCE_CONTAINER_NAME = ".carrier-17u-selector328-resources.zip";
    private static final long RESOURCE_CONTAINER_SIZE = 96460666L;
    private static final String RESOURCE_CONTAINER_SHA = "ad227a08ac54737652257a47c250de539b728fb26062ad096dec9be9b862ce53";
    private static final String PREPARE_LOCK = ".prepare.lock";
    private static final String OWNER_FILE = "owner-contract.txt";
    private static final String READY_FILE = "ready-contract.txt";
    private static final String STAGE_PREFIX = ".stage-t24-bottom-r4-";
    private static final String STAGE_OWNER_FILE = ".stage-owner";
    private static final String ASSET_PREFIX = "assets/m10r-legendary/";
    private static final String CARRIER = "inplace-hk-resources-only.apk";
    private static final String BOTTOM_RESOURCE = "hk-bottom-control-resources.ap_";
    private static final long[] SIZES = {95696515L, 747616L, 465L,
            13700L, 487L, 677L};
    private static final String[] SHAS = {
            "37c2ca3f5878fff499ad921653faee509096a66a50f2fc0e511ddeab9d29821f",
            "aee0dadf2ab49b90fd690c2918b20e7ca66e4a007a36b607d77c43c567263afe",
            "6b151d21b908ab4b37f8fc03117ea152ff627b2a8c16a7e3b0051aaae96d26e4",
            "4c44e4c27d419391cf86a9bea3766a57772bd75baacdd0d6e2b6329687892c42",
            "4702cd9023e6af0b706fc34eb3d5569996eff58618f3d6b67a2042f0157db580",
            "cf760b90c0edf2fb4aee6aec56c2c3da439999cb9752047fc8b52e3ad62f02be"
    };
    private static final String[] NAMES = {
            CARRIER, CARRIER + ".members.json", CARRIER + ".receipt.json",
            BOTTOM_RESOURCE, BOTTOM_RESOURCE + ".members.json", BOTTOM_RESOURCE + ".receipt.json"
    };
    private static final String[] ENTRY_NAMES = {
            ASSET_PREFIX + NAMES[0], ASSET_PREFIX + NAMES[1], ASSET_PREFIX + NAMES[2],
            ASSET_PREFIX + NAMES[3], ASSET_PREFIX + NAMES[4], ASSET_PREFIX + NAMES[5]
    };
    private static final Object LOCK = new Object();
    private static final ExecutorService WORKER = Executors.newSingleThreadExecutor(r -> {
        Thread thread = new Thread(r, "Leica-M10R-resource-prepare");
        thread.setDaemon(true);
        return thread;
    });
    private static volatile String readyRootPath;
    private static volatile String readyCarrierPath;
    private static volatile ReadySnapshot readySnapshot;
    private static boolean workerRunning;
    private static long workerEpoch;
    private static Runnable waitingPicker;
    private static volatile long lifecycleEpoch;
    private static WeakReference<Context> workerContext = new WeakReference<>(null);
    private static WeakReference<ClassLoader> workerLoader = new WeakReference<>(null);

    private M10RResourceCarrier() {}

    static String[] assetEntryNames() { return ENTRY_NAMES.clone(); }
    static String resourceContainerSha() { return RESOURCE_CONTAINER_SHA; }
    static long resourceContainerSize() { return RESOURCE_CONTAINER_SIZE; }
    static String resourceContainerName() { return RESOURCE_CONTAINER_NAME; }
    static String cacheDirectoryName() { return CACHE_DIR; }
    static String readyFileName() { return READY_FILE; }
    static String readyManifestVersion() { return "m10r-hk-ready-set-v3-bottom-r4r1"; }
    static boolean stageNameValid(String name) {
        return name != null && name.matches("\\.stage-t24-bottom-r4-[0-9a-f]{32}");
    }
    static String generatedStageName(String randomHex) {
        if (randomHex == null || !randomHex.matches("[0-9a-f]{32}"))
            throw new IllegalArgumentException("stage suffix must be 32 lowercase hex characters");
        return STAGE_PREFIX + randomHex;
    }
    static boolean exactChildren(String[] actual, String[] expected) {
        if (actual == null || expected == null || actual.length != expected.length) return false;
        String[] a = actual.clone(), e = expected.clone();
        Arrays.sort(a); Arrays.sort(e);
        return Arrays.equals(a, e);
    }
    static boolean singleReadySetPresent(int count) { return count == 1; }
    static boolean safePartialAsset(String name, int mode, long size) {
        int index = indexOfName(name);
        if (index < 0 || size < 0 || size > SIZES[index]) return false;
        return mode == 0600 || mode == 0444 && size == SIZES[index];
    }
    static boolean sameSnapshotBinding(Object boundContext, Object boundLoader,
                                       Object candidateContext, Object candidateLoader) {
        return candidateContext != null && candidateLoader != null
                && boundContext == candidateContext && boundLoader == candidateLoader;
    }

    static boolean validResourceArchivePath(String path) {
        return path != null && !path.isEmpty() && new File(path).isAbsolute();
    }

    /** Fast, main-thread-safe lookup. Full hashes were checked by prepare() on the worker. */
    static File readyFile(Context cameraContext, ClassLoader definingLoader) {
        if (cameraContext == null) return null;
        synchronized (LOCK) {
            ReadySnapshot snapshot = readySnapshot;
            if (snapshot == null || readyRootPath == null || readyCarrierPath == null) return null;
            try {
                if (!snapshot.isBoundTo(cameraContext, definingLoader)) return null;
                File cache = checkedCacheDirectory(cameraContext);
                StructStat cacheStat = Os.lstat(cache.getAbsolutePath());
                if (!isDirectory(cacheStat) || cacheStat.st_uid != Process.myUid()
                        || (cacheStat.st_mode & 02000) == 0) return null;
                Owner owner = new Owner(cacheStat.st_uid, cacheStat.st_gid, Os.getegid(),
                        Os.getxattr(cache.getAbsolutePath(), "security.selinux"));
                File root = new File(cache, CACHE_DIR);
                File stage = new File(readyRootPath);
                if (!root.getCanonicalPath().equals(snapshot.rootPath)
                        || !stage.getCanonicalPath().equals(snapshot.stagePath)
                        || !readyCarrierPath.equals(new File(stage, CARRIER).getCanonicalPath())) {
                    readyRootPath = null;
                    readyCarrierPath = null;
                    readySnapshot = null;
                    return null;
                }
                requireIdentity(root, snapshot.rootIdentity, owner, owner.gid, 0700, "resource directory");
                requireIdentity(stage, snapshot.stageIdentity, owner, owner.fileGid, 0700, "ready set directory");
                requireContext(root, owner);
                requireContext(stage, owner);
                requireFileIdentity(new File(root, OWNER_FILE), snapshot.ownerIdentity, owner, 0444,
                        ownerContract(owner).getBytes("UTF-8"));
                requireFileIdentity(new File(root, PREPARE_LOCK), snapshot.lockIdentity, owner, 0600,
                        new byte[0]);
                requireFileIdentity(new File(stage, STAGE_OWNER_FILE), snapshot.stageOwnerIdentity, owner, 0444,
                        stageOwnerContract(stage).getBytes("UTF-8"));
                requireFileIdentity(new File(stage, READY_FILE), snapshot.readyIdentity, owner, 0444,
                        snapshot.manifest);
                for (int i = 0; i < NAMES.length; i++)
                    requireAssetIdentity(new File(stage, NAMES[i]), snapshot.assetIdentities[i], owner, i);
                File carrier = new File(stage, CARRIER);
                requireContext(carrier, owner);
                return carrier;
            } catch (Throwable ignored) {
                readyRootPath = null;
                readyCarrierPath = null;
                readySnapshot = null;
                return null;
            }
        }
    }

    /** Returns the separately pinned package-ID-0x80 resource sidecar from the same ready set. */
    static File bottomControlResourcesFile(Context cameraContext, ClassLoader definingLoader) {
        if (readyFile(cameraContext, definingLoader) == null) return null;
        synchronized (LOCK) {
            ReadySnapshot snapshot = readySnapshot;
            if (snapshot == null || !snapshot.isBoundTo(cameraContext, definingLoader)) return null;
            try {
                File stage = new File(snapshot.stagePath).getCanonicalFile();
                if (!stage.getCanonicalPath().equals(snapshot.stagePath)) return null;
                File sidecar = new File(stage, BOTTOM_RESOURCE);
                File canonical = sidecar.getCanonicalFile();
                if (!canonical.getParentFile().equals(stage) || Files.isSymbolicLink(sidecar.toPath()))
                    return null;
                File cache = checkedCacheDirectory(cameraContext);
                StructStat cacheStat = Os.lstat(cache.getAbsolutePath());
                if (!isDirectory(cacheStat) || cacheStat.st_uid != Process.myUid()
                        || (cacheStat.st_mode & 02000) == 0) return null;
                Owner owner = new Owner(cacheStat.st_uid, cacheStat.st_gid, Os.getegid(),
                        Os.getxattr(cache.getAbsolutePath(), "security.selinux"));
                requireIdentity(stage, snapshot.stageIdentity, owner, owner.fileGid, 0700,
                        "bottom-control ready set");
                requireContext(stage, owner);
                requireAssetIdentity(canonical, snapshot.assetIdentities[3], owner, 3);
                BottomControlResourcesContract.verify(canonical.getAbsolutePath());
                return canonical;
            } catch (Throwable ignored) {
                return null;
            }
        }
    }

    static boolean isReady(Context cameraContext, String carrierPath, ClassLoader definingLoader) {
        File ready = readyFile(cameraContext, definingLoader);
        if (ready == null || carrierPath == null) return false;
        try {
            File cache = checkedCacheDirectory(cameraContext);
            ReadySnapshot snapshot = readySnapshot;
            if (snapshot == null) return false;
            File rawRequested = new File(carrierPath);
            if (!rawRequested.isAbsolute()) return false;
            File requested = rawRequested.getAbsoluteFile();
            File canonicalRequested = requested.getCanonicalFile();
            File stage = new File(snapshot.stagePath).getCanonicalFile();
            return CARRIER.equals(requested.getName()) && !Files.isSymbolicLink(requested.toPath())
                    && stage.equals(canonicalRequested.getParentFile())
                    && ready.getCanonicalFile().equals(canonicalRequested);
        }
        catch (Exception ignored) { return false; }
    }

    /** Begins or coalesces extraction. Call only from the exact Nezha picker hook. */
    static void prepareAsync(Context cameraContext, String resourceArchivePath, String resourceArchiveSha,
                             String resourceArchiveIdentity, ClassLoader definingLoader) {
        prepareAsync(cameraContext, resourceArchivePath, resourceArchiveSha, resourceArchiveIdentity,
                definingLoader, null);
    }

    static void prepareAsync(Context cameraContext, String resourceArchivePath, String resourceArchiveSha,
                             String resourceArchiveIdentity, ClassLoader definingLoader, Runnable handoff) {
        if (cameraContext == null || definingLoader == null
                || cameraContext.getClass().getClassLoader() != definingLoader
                || !validResourceArchivePath(resourceArchivePath)
                || !RESOURCE_CONTAINER_SHA.equals(resourceArchiveSha)
                || !validResourceArchiveIdentity(resourceArchiveIdentity)) {
            Log.w(TAG, "M10R carrier unavailable: pinned standalone resource archive contract missing");
            return;
        }
        final File cache;
        final File resourceArchive;
        try { cache = checkedCacheDirectory(cameraContext); }
        catch (Exception error) {
            Log.w(TAG, "M10R carrier unavailable: Camera cache context rejected");
            return;
        }
        try {
            resourceArchive = checkedContextInput(cameraContext.getCacheDir(), cache,
                    resourceArchivePath, RESOURCE_CONTAINER_NAME);
        } catch (Exception error) {
            Log.w(TAG, "M10R carrier unavailable: standalone archive is outside Camera cache");
            return;
        }
        final long requestEpoch;
        synchronized (LOCK) {
            if (workerRunning) {
                if (handoff != null && (workerEpoch != lifecycleEpoch || workerContext.get() != cameraContext
                        || workerLoader.get() != definingLoader)) waitingPicker = handoff;
                return;
            }
            if (readyFile(cameraContext, definingLoader) != null) return;
            workerRunning = true;
            requestEpoch = workerEpoch = lifecycleEpoch;
            workerContext = new WeakReference<>(cameraContext);
            workerLoader = new WeakReference<>(definingLoader);
        }
        final String archive = resourceArchive.getAbsolutePath();
        WORKER.execute(() -> {
            try {
                ReadySnapshot snapshot = prepare(cameraContext, cache, archive, resourceArchiveSha,
                        resourceArchiveIdentity, definingLoader);
                File carrier = snapshot.carrier;
                synchronized (LOCK) {
                    if (requestEpoch == lifecycleEpoch && workerContext.get() == cameraContext
                            && workerLoader.get() == definingLoader) {
                        readyRootPath = snapshot.stagePath;
                        readyCarrierPath = carrier.getCanonicalPath();
                        readySnapshot = snapshot;
                    } else {
                        readyRootPath = null;
                        readyCarrierPath = null;
                        readySnapshot = null;
                    }
                }
                if (requestEpoch == lifecycleEpoch)
                    Log.i(TAG, "M10R carrier ready; SHA256=" + SHAS[0]);
                else Log.i(TAG, "M10R carrier snapshot discarded after Camera lifecycle change");
                if (requestEpoch == lifecycleEpoch && readySnapshot == snapshot) {
                    new Handler(Looper.getMainLooper()).post(
                            () -> M10RLegendStylePanel.onBottomResourcesReady(cameraContext, definingLoader));
                }
            } catch (Throwable error) {
                Log.w(TAG, "M10R carrier preparation failed closed: " + error.getClass().getSimpleName());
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

    /** Drop only the in-memory resource snapshot for this Camera lifecycle. Disk state is reverified on entry. */
    static void invalidate(Context cameraContext, ClassLoader definingLoader) {
        synchronized (LOCK) {
            ReadySnapshot snapshot = readySnapshot;
            boolean snapshotBound = snapshot != null && snapshot.isBoundTo(cameraContext, definingLoader);
            boolean workerBound = workerRunning && workerContext.get() == cameraContext
                    && workerLoader.get() == definingLoader;
            if (snapshotBound || workerBound) {
                lifecycleEpoch++;
                readyRootPath = null;
                readyCarrierPath = null;
                readySnapshot = null;
            }
        }
    }

    private static ReadySnapshot prepare(Context cameraContext, File cacheDir, String resourceArchivePath,
                                         String resourceArchiveSha, String resourceArchiveIdentity,
                                         ClassLoader definingLoader) throws Exception {
        if (cameraContext.getClass().getClassLoader() != definingLoader)
            throw new SecurityException("Camera defining loader changed before resource preparation");
        File contextCache = checkedCacheDirectory(cameraContext);
        if (!contextCache.equals(cacheDir))
            throw new SecurityException("Camera Activity cache identity changed before resource preparation");
        File cache = requireCanonicalCacheDirectory(cacheDir);
        StructStat cacheStat = Os.lstat(cache.getAbsolutePath());
        if (!isDirectory(cacheStat) || cacheStat.st_uid != Process.myUid()
                || (cacheStat.st_mode & 02000) == 0)
            throw new SecurityException("Camera cache owner/type/setgid contract mismatch: uid="
                    + cacheStat.st_uid + " gid=" + cacheStat.st_gid + " mode="
                    + Integer.toOctalString(cacheStat.st_mode & 07777));
        byte[] cacheContext = Os.getxattr(cache.getAbsolutePath(), "security.selinux");
        if (cacheContext == null || cacheContext.length == 0)
            throw new SecurityException("Camera cache SELinux context unavailable");
        Owner owner = new Owner(cacheStat.st_uid, cacheStat.st_gid, Os.getegid(), cacheContext);
        File root = new File(cache, CACHE_DIR);
        StructStat rootStat = statOrNull(root);
        if (rootStat == null) {
            try { Os.mkdir(root.getAbsolutePath(), 0700); }
            catch (ErrnoException error) {
                if (error.errno != OsConstants.EEXIST) throw error;
            }
            rootStat = Os.lstat(root.getAbsolutePath());
            if ((rootStat.st_mode & 07777) != 0700) Os.chmod(root.getAbsolutePath(), 0700);
            rootStat = Os.lstat(root.getAbsolutePath());
            fsyncDirectory(cache);
        }
        requireDirectory(rootStat, owner, owner.gid, 0700, "resource directory");
        requireContext(root, owner);
        Identity rootId = identity(rootStat);
        File stage = null;
        Identity stageId = null;
        Identity stageOwnerId = null;
        List<PathIdentity> stageFiles = new ArrayList<>();
        try (PrepareLock prepareLock = acquirePrepareLock(root, owner)) {
            File ownerFile = new File(root, OWNER_FILE);
            byte[] ownerBytes = ownerContract(owner).getBytes("UTF-8");
            StructStat ownerStat = statOrNull(ownerFile);
            Identity ownerId;
            if (ownerStat == null) {
                String[] entries = root.list();
                if (entries == null || entries.length != 1 || !PREPARE_LOCK.equals(entries[0]))
                    throw new SecurityException("resource root lacks its owner contract and is not otherwise empty");
                ownerId = writeBytes(ownerFile, ownerBytes, owner, 0444);
            } else {
                verifyBytes(ownerFile, ownerBytes, owner, 0444);
                ownerId = identity(Os.lstat(ownerFile.getAbsolutePath()));
            }
            fsyncDirectory(root);

            ReadySnapshot existing = findReadyOrCleanIncomplete(root, owner, rootId, ownerId,
                    prepareLock.identity, cameraContext, definingLoader);
            if (existing != null) return existing;
            File archive = checkedContextInput(cameraContext.getCacheDir(), cache,
                    resourceArchivePath, RESOURCE_CONTAINER_NAME);
            verifyResourceArchive(cameraContext, archive, owner, resourceArchiveSha, resourceArchiveIdentity);
            ZipEntry[] entries;
            try (ZipFile resourceContainer = new ZipFile(archive)) { entries = findPinnedAssets(resourceContainer); }

            stage = new File(root, generatedStageName(UUID.randomUUID().toString().replace("-", "")));
            Os.mkdir(stage.getAbsolutePath(), 0700);
            Os.chmod(stage.getAbsolutePath(), 0700);
            stageId = identity(Os.lstat(stage.getAbsolutePath()));
            requireDirectory(Os.lstat(stage.getAbsolutePath()), owner, owner.fileGid, 0700, "staging directory");
            requireContext(stage, owner);
            stageOwnerId = writeBytes(new File(stage, STAGE_OWNER_FILE),
                    stageOwnerContract(stage).getBytes("UTF-8"), owner, 0444);
            fsyncDirectory(root);

            Identity[] assetIds = new Identity[NAMES.length];
            try (ZipFile module = new ZipFile(archive)) {
                for (int i = 0; i < entries.length; i++) {
                    File target = new File(stage, NAMES[i]);
                    try (InputStream in = module.getInputStream(entries[i])) {
                        assetIds[i] = writeStream(target, in, i, owner);
                    }
                    stageFiles.add(new PathIdentity(target, assetIds[i]));
                }
            }

            for (int i = 0; i < NAMES.length; i++)
                verifyAsset(new File(stage, NAMES[i]), i, owner, assetIds[i]);
            InplaceResourcesContract.verify(new File(stage, CARRIER).getAbsolutePath());
            BottomControlResourcesContract.verify(new File(stage, BOTTOM_RESOURCE).getAbsolutePath());
            verifyResourceArchive(cameraContext, archive, owner, resourceArchiveSha, resourceArchiveIdentity);
            byte[] readyBytes = readyContract(root, ownerFile, new File(root, PREPARE_LOCK), stage,
                    new File(stage, STAGE_OWNER_FILE), owner, assetIds, rootId, ownerId,
                    prepareLock.identity, stageId, stageOwnerId).getBytes("UTF-8");
            Identity readyId = writeBytes(new File(stage, READY_FILE), readyBytes, owner, 0444);
            stageFiles.add(new PathIdentity(new File(stage, READY_FILE), readyId));
            fsyncDirectory(stage);
            if (cameraContext.getClass().getClassLoader() != definingLoader
                    || !checkedCacheDirectory(cameraContext).equals(cache))
                throw new SecurityException("Camera Activity/defining loader changed before ready commit");
            ReadySnapshot snapshot = verifyReadySet(root, stage, owner, rootId, ownerId,
                    prepareLock.identity, cameraContext, definingLoader);
            stage = null;
            return snapshot;
        } catch (Throwable failure) {
            cleanupOwnStage(stage, stageId, stageOwnerId, stageFiles, owner);
            if (failure instanceof Exception) throw (Exception)failure;
            throw new RuntimeException(failure);
        }
    }

    private static PrepareLock acquirePrepareLock(File root, Owner owner) throws Exception {
        File path = new File(root, PREPARE_LOCK);
        FileDescriptor descriptor;
        StructStat existing = statOrNull(path);
        if (existing == null) {
            try {
                descriptor = Os.open(path.getAbsolutePath(), OsConstants.O_RDWR | OsConstants.O_CREAT
                        | OsConstants.O_EXCL | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0600);
            } catch (ErrnoException error) {
                if (error.errno != OsConstants.EEXIST) throw error;
                descriptor = Os.open(path.getAbsolutePath(), OsConstants.O_RDWR
                        | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0);
            }
        } else {
            descriptor = Os.open(path.getAbsolutePath(), OsConstants.O_RDWR
                    | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0);
        }
        FileOutputStream stream = null;
        try {
            StructStat opened = Os.fstat(descriptor);
            StructStat linked = Os.lstat(path.getAbsolutePath());
            requireFileStat(path, opened, owner, 0600, 0);
            if (!same(identity(opened), identity(linked)))
                throw new SecurityException("prepare lock path changed during open");
            stream = new FileOutputStream(descriptor);
            FileLock lock;
            try { lock = stream.getChannel().tryLock(); }
            catch (OverlappingFileLockException busy) { lock = null; }
            if (lock == null) throw new IOException("resource preparation is active in another process");
            fsyncDirectory(root);
            return new PrepareLock(path, identity(opened), stream, lock);
        } catch (Throwable error) {
            try { if (stream != null) stream.close(); else Os.close(descriptor); }
            catch (Throwable ignored) { }
            if (error instanceof Exception) throw (Exception) error;
            throw new RuntimeException(error);
        }
    }

    private static ReadySnapshot findReadyOrCleanIncomplete(File root, Owner owner, Identity rootId,
            Identity ownerId, Identity lockId, Context cameraContext, ClassLoader definingLoader) throws Exception {
        String[] children = root.list();
        if (children == null) throw new SecurityException("cannot enumerate resource namespace");
        List<ReadySnapshot> ready = new ArrayList<>();
        for (String name : children) {
            if (OWNER_FILE.equals(name) || PREPARE_LOCK.equals(name)) continue;
            if (!stageNameValid(name))
                throw new SecurityException("unexpected resource namespace entry: " + name);
            File stage = new File(root, name);
            File manifest = new File(stage, READY_FILE);
            StructStat readyStat = statOrNull(manifest);
            if (readyStat != null) {
                if (!isRegular(readyStat) || (readyStat.st_mode & 07777) != 0444
                        && (readyStat.st_mode & 07777) != 0600)
                    throw new SecurityException("ready manifest exists but is not a committed regular file: " + name);
                if ((readyStat.st_mode & 07777) == 0600) cleanupIncompleteSet(root, stage, owner);
                else ready.add(verifyReadySet(root, stage, owner, rootId, ownerId, lockId,
                        cameraContext, definingLoader));
            } else {
                cleanupIncompleteSet(root, stage, owner);
            }
        }
        if (!ready.isEmpty() && !singleReadySetPresent(ready.size()))
            throw new SecurityException("multiple verified ready sets; preserving ambiguous resources");
        return ready.isEmpty() ? null : ready.get(0);
    }

    private static ReadySnapshot verifyReadySet(File root, File stage, Owner owner, Identity rootId,
            Identity ownerId, Identity lockId, Context cameraContext, ClassLoader definingLoader) throws Exception {
        if (!stageNameValid(stage.getName()))
            throw new SecurityException("ready set name is not generated by this contract");
        StructStat rootStat = Os.lstat(root.getAbsolutePath());
        requireIdentity(root, rootId, owner, owner.gid, 0700, "resource directory");
        File ownerFile = new File(root, OWNER_FILE);
        File lockFile = new File(root, PREPARE_LOCK);
        requireFileIdentity(ownerFile, ownerId, owner, 0444, ownerContract(owner).getBytes("UTF-8"));
        requireFileIdentity(lockFile, lockId, owner, 0600, new byte[0]);
        requireDirectory(Os.lstat(stage.getAbsolutePath()), owner, owner.fileGid, 0700, "ready set directory");
        requireContext(stage, owner);
        File marker = new File(stage, STAGE_OWNER_FILE);
        Identity markerId = identity(Os.lstat(marker.getAbsolutePath()));
        requireFileIdentity(marker, markerId, owner, 0444, stageOwnerContract(stage).getBytes("UTF-8"));
        String[] children = stage.list();
        if (children == null) throw new SecurityException("cannot enumerate ready set");
        String[] expected = new String[NAMES.length + 2];
        System.arraycopy(NAMES, 0, expected, 0, NAMES.length);
        expected[NAMES.length] = STAGE_OWNER_FILE;
        expected[NAMES.length + 1] = READY_FILE;
        if (!exactChildren(children, expected))
            throw new SecurityException("ready set entry list does not match the pinned manifest");
        Identity[] assetIds = new Identity[NAMES.length];
        for (int i = 0; i < NAMES.length; i++)
            assetIds[i] = verifyAsset(new File(stage, NAMES[i]), i, owner, null);
        Identity stageId = identity(Os.lstat(stage.getAbsolutePath()));
        byte[] manifest = readyContract(root, ownerFile, lockFile, stage, marker, owner, assetIds,
                rootId, ownerId, lockId, stageId, markerId).getBytes("UTF-8");
        File readyFile = new File(stage, READY_FILE);
        Identity readyId = identity(Os.lstat(readyFile.getAbsolutePath()));
        requireFileIdentity(readyFile, readyId, owner, 0444, manifest);
        InplaceResourcesContract.verify(new File(stage, CARRIER).getAbsolutePath());
        BottomControlResourcesContract.verify(new File(stage, BOTTOM_RESOURCE).getAbsolutePath());
        if (cameraContext.getClass().getClassLoader() != definingLoader
                || !checkedCacheDirectory(cameraContext).equals(root.getParentFile()))
            throw new SecurityException("Camera Activity/defining loader changed while reading ready set");
        return new ReadySnapshot(root, stage, new File(stage, CARRIER), rootId, ownerId, lockId,
                stageId, markerId, readyId, assetIds, manifest, cameraContext, definingLoader);
    }

    private static void cleanupIncompleteSet(File root, File stage, Owner owner) throws Exception {
        StructStat stageStat = Os.lstat(stage.getAbsolutePath());
        requireDirectory(stageStat, owner, owner.fileGid, 0700, "incomplete set directory");
        requireContext(stage, owner);
        Identity stageId = identity(stageStat);
        File marker = new File(stage, STAGE_OWNER_FILE);
        verifyBytes(marker, stageOwnerContract(stage).getBytes("UTF-8"), owner, 0444);
        List<PathIdentity> files = new ArrayList<>();
        String[] children = stage.list();
        if (children == null) throw new SecurityException("cannot enumerate incomplete set");
        for (String child : children) {
            if (!STAGE_OWNER_FILE.equals(child) && !READY_FILE.equals(child) && !isKnownName(child))
                throw new SecurityException("unknown entry in incomplete resource set: " + child);
            File file = new File(stage, child);
            StructStat stat = Os.lstat(file.getAbsolutePath());
                if (!isRegular(stat) || stat.st_uid != owner.uid || stat.st_gid != owner.fileGid
                    || stat.st_nlink != 1 || (stat.st_mode & 07777) != 0600 && (stat.st_mode & 07777) != 0444)
                throw new SecurityException("unsafe incomplete resource entry: " + child);
            requireContext(file, owner);
            if (STAGE_OWNER_FILE.equals(child)) {
                verifyBytes(file, stageOwnerContract(stage).getBytes("UTF-8"), owner, 0444);
            } else if (READY_FILE.equals(child)) {
                if ((stat.st_mode & 07777) != 0600 || stat.st_size > 4096)
                    throw new SecurityException("unverified ready contract is not an interrupted write");
            } else {
                int index = indexOfName(child);
                if (index < 0 || !safePartialAsset(child, stat.st_mode & 07777, stat.st_size))
                    throw new SecurityException("incomplete asset exceeds its pinned size: " + child);
                if ((stat.st_mode & 07777) == 0444) {
                    verifyAsset(file, index, owner, identity(stat));
                }
            }
            files.add(new PathIdentity(file, identity(stat)));
        }
        for (PathIdentity file : files) cleanupOwned(file.path, file.identity, owner);
        String[] remaining = stage.list();
        if (remaining == null || remaining.length != 0)
            throw new SecurityException("incomplete resource set changed during cleanup");
        removeDirectoryIfSame(stage, stageId, owner);
        fsyncDirectory(root);
    }

    private static ZipEntry[] findPinnedAssets(ZipFile module) throws Exception {
        ZipEntry[] found = new ZipEntry[ENTRY_NAMES.length];
        Enumeration<? extends ZipEntry> all = module.entries();
        while (all.hasMoreElements()) {
            ZipEntry entry = all.nextElement();
            for (int i = 0; i < ENTRY_NAMES.length; i++) if (ENTRY_NAMES[i].equals(entry.getName())) {
                if (found[i] != null) throw new SecurityException("Duplicate resource asset entry");
                found[i] = entry;
            }
        }
        for (int i = 0; i < found.length; i++) {
            if (found[i] == null || found[i].isDirectory() || found[i].getSize() != SIZES[i]
                    || found[i].getMethod() != ZipEntry.STORED)
                throw new SecurityException("Resource asset packaging contract mismatch: " + ENTRY_NAMES[i]);
        }
        return found;
    }

    private static Identity writeStream(File target, InputStream input, int index, Owner owner) throws Exception {
        FileDescriptor descriptor = Os.open(target.getAbsolutePath(),
                OsConstants.O_WRONLY | OsConstants.O_CREAT | OsConstants.O_EXCL
                        | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0600);
        Identity created = identity(Os.fstat(descriptor));
        try {
            verifyStat(target, created, owner, 0600, 0);
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            long count = 0;
            byte[] bytes = new byte[65536];
            try (FileOutputStream output = new FileOutputStream(descriptor)) {
                for (int read; (read = input.read(bytes)) != -1;) {
                    count += read;
                    if (count > SIZES[index]) throw new SecurityException("Resource asset exceeds pinned size");
                    digest.update(bytes, 0, read);
                    output.write(bytes, 0, read);
                }
                output.flush();
                output.getFD().sync();
            }
            if (count != SIZES[index] || !SHAS[index].equals(hex(digest.digest())))
                throw new SecurityException("Resource asset bytes do not match exact source SHA");
            Os.chmod(target.getAbsolutePath(), 0444);
            outputSyncMetadata(target);
            verifyStat(target, created, owner, 0444, SIZES[index]);
            verifyAsset(target, index, owner, created);
            fsyncDirectory(target.getParentFile());
            return created;
        } catch (Throwable failure) {
            cleanupOwned(target, created, owner);
            if (failure instanceof Exception) throw (Exception)failure;
            throw new RuntimeException(failure);
        }
    }

    private static Identity writeBytes(File target, byte[] bytes, Owner owner, int mode) throws Exception {
        FileDescriptor descriptor = Os.open(target.getAbsolutePath(),
                OsConstants.O_WRONLY | OsConstants.O_CREAT | OsConstants.O_EXCL
                        | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0600);
        Identity created = identity(Os.fstat(descriptor));
        try (FileOutputStream output = new FileOutputStream(descriptor)) {
            verifyStat(target, created, owner, 0600, 0);
            output.write(bytes);
            output.flush();
            output.getFD().sync();
            Os.chmod(target.getAbsolutePath(), mode);
            output.getFD().sync();
            verifyStat(target, created, owner, mode, bytes.length);
            verifyBytes(target, bytes, owner, mode);
            fsyncDirectory(target.getParentFile());
            return created;
        } catch (Throwable failure) {
            cleanupOwned(target, created, owner);
            if (failure instanceof Exception) throw (Exception)failure;
            throw new RuntimeException(failure);
        }
    }

    private static Identity verifyAsset(File file, int index, Owner owner, Identity expected) throws Exception {
        StructStat pathStat = Os.lstat(file.getAbsolutePath());
        requireFileStat(file, pathStat, owner, 0444, SIZES[index]);
        Identity pathId = identity(pathStat);
        if (expected != null && !same(expected, pathId))
            throw new SecurityException("Carrier file path changed after exclusive creation: " + file.getName());
        FileDescriptor descriptor = Os.open(file.getAbsolutePath(),
                OsConstants.O_RDONLY | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0);
        try {
            StructStat opened = Os.fstat(descriptor);
            requireFileStat(file, opened, owner, 0444, SIZES[index]);
            if (!same(pathId, identity(opened)))
                throw new SecurityException("Carrier descriptor and path identify different files: " + file.getName());
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream in = new FileInputStream(descriptor)) {
                byte[] b = new byte[65536];
                for (int n; (n = in.read(b)) != -1;) digest.update(b, 0, n);
            }
            if (!SHAS[index].equals(hex(digest.digest())))
                throw new SecurityException("Carrier file SHA mismatch: " + file.getName());
            StructStat after = Os.lstat(file.getAbsolutePath());
            requireFileStat(file, after, owner, 0444, SIZES[index]);
            if (!same(pathId, identity(after)))
                throw new SecurityException("Carrier file path changed during read-back: " + file.getName());
            return pathId;
        } finally { try { Os.close(descriptor); } catch (Throwable ignored) { } }
    }

    private static void verifyBytes(File file, byte[] expected, Owner owner, int mode) throws Exception {
        StructStat stat = Os.lstat(file.getAbsolutePath());
        requireFileStat(file, stat, owner, mode, expected.length);
        Identity pathId = identity(stat);
        FileDescriptor descriptor = Os.open(file.getAbsolutePath(),
                OsConstants.O_RDONLY | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0);
        try {
            StructStat opened = Os.fstat(descriptor);
            requireFileStat(file, opened, owner, mode, expected.length);
            if (!same(pathId, identity(opened)))
                throw new SecurityException("contract descriptor and path identify different files: " + file.getName());
            byte[] actual = new byte[expected.length];
            try (FileInputStream in = new FileInputStream(descriptor)) {
                int offset = 0;
                while (offset < actual.length) {
                    int n = in.read(actual, offset, actual.length - offset);
                    if (n < 0) throw new SecurityException("Truncated contract file");
                    offset += n;
                }
                if (in.read() != -1) throw new SecurityException("Contract file grew while reading");
            }
            if (!MessageDigest.isEqual(expected, actual)) throw new SecurityException("Contract contents mismatch");
            StructStat after = Os.lstat(file.getAbsolutePath());
            requireFileStat(file, after, owner, mode, expected.length);
            if (!same(pathId, identity(after)))
                throw new SecurityException("contract path changed during read-back: " + file.getName());
        } finally { try { Os.close(descriptor); } catch (Throwable ignored) { } }
    }

    private static void cleanupOwnStage(File stage, Identity stageId, Identity ownerId,
            List<PathIdentity> files, Owner owner) {
        if (stage == null || stageId == null) return;
        for (PathIdentity file : files) cleanupOwned(file.path, file.identity, owner);
        cleanupOwned(new File(stage, STAGE_OWNER_FILE), ownerId, owner);
        removeDirectoryIfSame(stage, stageId, owner);
    }

    private static boolean isKnownName(String value) {
        for (String name : NAMES) if (name.equals(value)) return true;
        return false;
    }

    private static int indexOfName(String value) {
        for (int i = 0; i < NAMES.length; i++) if (NAMES[i].equals(value)) return i;
        return -1;
    }

    private static String ownerContract(Owner owner) {
        return "m10r-hk-carrier-owner-v3\nuid=" + owner.uid + "\ncacheGid=" + owner.gid
                + "\nfileGid=" + owner.fileGid + "\n";
    }

    private static String stageOwnerContract(File stage) {
        return "m10r-hk-stage-owner-v2\nset=" + stage.getName() + "\n";
    }

    private static String readyContract(File root, File ownerFile, File lockFile, File stage, File marker,
            Owner owner, Identity[] assetIds, Identity rootId, Identity ownerId, Identity lockId,
            Identity stageId, Identity markerId) {
        String[] assetIdentities = new String[assetIds.length];
        for (int i = 0; i < assetIds.length; i++) assetIdentities[i] = identityText(assetIds[i]);
        return buildReadyContract(stage.getName(), owner.uid, owner.gid, owner.fileGid,
                identityText(rootId), identityText(ownerId), identityText(lockId), identityText(stageId),
                identityText(markerId), NAMES, assetIdentities, SIZES, SHAS);
    }

    static String buildReadyContract(String stageName, long uid, long cacheGid, long fileGid,
            String rootIdentity, String ownerIdentity, String lockIdentity, String stageIdentity,
            String markerIdentity, String[] names, String[] assetIdentities, long[] sizes, String[] hashes) {
        if (!stageNameValid(stageName) || names == null || assetIdentities == null || sizes == null
                || hashes == null || names.length != assetIdentities.length
                || names.length != sizes.length || names.length != hashes.length)
            throw new IllegalArgumentException("invalid ready-set contract inputs");
        StringBuilder out = new StringBuilder(readyManifestVersion()).append("\nset=")
                .append(stageName).append("\nuid=").append(uid).append("\ncacheGid=").append(cacheGid)
                .append("\nfileGid=").append(fileGid).append("\nroot=").append(rootIdentity)
                .append("\nowner=").append(ownerIdentity).append("\nlock=").append(lockIdentity)
                .append("\nstage=").append(stageIdentity).append("\nmarker=").append(markerIdentity).append('\n');
        for (int i = 0; i < names.length; i++)
            out.append("asset=").append(names[i]).append('|').append(assetIdentities[i]).append("|0444|")
                    .append(sizes[i]).append("|1|").append(hashes[i]).append('\n');
        return out.toString();
    }

    private static String identityText(Identity value) {
        return value.dev + "|" + value.ino + "|" + value.uid + "|" + value.gid;
    }

    private static void requireFileIdentity(File path, Identity expected, Owner owner, int mode, byte[] bytes)
            throws Exception {
        StructStat stat = Os.lstat(path.getAbsolutePath());
        requireFileStat(path, stat, owner, mode, bytes.length);
        if (!same(expected, identity(stat)))
            throw new SecurityException("file device/inode/owner identity changed: " + path.getName());
        verifyBytes(path, bytes, owner, mode);
    }

    private static StructStat statOrNull(File file) throws ErrnoException {
        try { return Os.lstat(file.getAbsolutePath()); }
        catch (ErrnoException error) {
            if (error.errno == OsConstants.ENOENT) return null;
            throw error;
        }
    }

    static File canonicalContextCachePath(File supplied) throws Exception {
        if (supplied == null || !supplied.isAbsolute())
            throw new SecurityException("Camera Context cache path is not absolute");
        File absolute = supplied.getAbsoluteFile();
        if (Files.isSymbolicLink(absolute.toPath()))
            throw new SecurityException("Camera Context cache directory itself is a symbolic link");
        return absolute.getCanonicalFile();
    }

    static File checkedContextInput(File contextCache, File canonicalCache, String inputPath,
                                    String expectedName) throws Exception {
        if (contextCache == null || canonicalCache == null || inputPath == null
                || !canonicalCache.isAbsolute() || !canonicalCache.equals(canonicalCache.getCanonicalFile()))
            throw new SecurityException("Camera Context cache binding is invalid");
        if (!canonicalCache.equals(canonicalContextCachePath(contextCache)))
            throw new SecurityException("canonical cache does not come from the supplied Camera Context path");
        File expected = new File(contextCache, expectedName).getAbsoluteFile();
        File input = new File(inputPath).getAbsoluteFile();
        if (!input.isAbsolute() || !expected.equals(input) || !expectedName.equals(input.getName())
                || Files.isSymbolicLink(input.toPath()))
            throw new SecurityException("carrier input is not the exact regular Camera-cache child");
        File canonicalInput = input.getCanonicalFile();
        if (!canonicalCache.equals(canonicalInput.getParentFile())
                || !expectedName.equals(canonicalInput.getName()))
            throw new SecurityException("carrier input canonical parent is outside the Camera Context cache");
        return input;
    }

    static boolean validCameraCacheOwner(long uid, long cacheGid) {
        // Android maps application IDs 10000–19999 to cache group IDs 20000–29999 for each user.
        long appId = uid % 100000;
        return appId >= 10000 && appId <= 19999 && uid <= Integer.MAX_VALUE - 10000L
                && cacheGid == uid + 10000;
    }

    static boolean validCameraCacheContext(String context) {
        return context != null && context.matches("u:object_r:app_data_file:s0(?::c[0-9]{1,4}(?:,c[0-9]{1,4}){0,3})?");
    }

    static boolean validResourceArchiveIdentity(String value) {
        if (value == null) return false;
        String[] fields = value.split("\\|", -1);
        if (fields.length != 9) return false;
        for (int i : new int[]{0, 1, 2, 3, 5, 7, 8})
            if (fields[i].isEmpty() || !fields[i].matches("[0-9]+")) return false;
        if (fields[4].isEmpty() || !fields[4].matches("[0-7]+")
                || !validCameraCacheContext(fields[6]) || !"1".equals(fields[7])) return false;
        try {
            long dev = Long.parseLong(fields[0]), ino = Long.parseLong(fields[1]);
            long uid = Long.parseLong(fields[2]), gid = Long.parseLong(fields[3]);
            long size = Long.parseLong(fields[5]), mtime = Long.parseLong(fields[8]);
            return dev >= 0 && ino > 0 && size == RESOURCE_CONTAINER_SIZE
                    && validCameraCacheOwner(uid, gid) && mtime > 0 && Integer.parseInt(fields[4], 8) == 0444;
        } catch (NumberFormatException invalid) { return false; }
    }

    private static String resourceArchiveIdentity(StructStat stat, byte[] context) throws Exception {
        String normalized = new String(context, "UTF-8");
        int nuls = 0;
        for (int i = 0; i < normalized.length(); i++) if (normalized.charAt(i) == '\0') nuls++;
        if (nuls == 1 && normalized.endsWith("\0")) normalized = normalized.substring(0, normalized.length() - 1);
        else if (nuls != 0) throw new SecurityException("resource archive context has embedded/multiple NUL");
        return stat.st_dev + "|" + stat.st_ino + "|" + stat.st_uid + "|" + stat.st_gid + "|"
                + Integer.toOctalString(stat.st_mode & 07777) + "|" + stat.st_size + "|" + normalized
                + "|" + stat.st_nlink + "|" + stat.st_mtime;
    }

    /** Identity seam shared with the no-clobber bootstrap for the combined module asset. */
    static String resourceArchiveIdentity(File archive) throws Exception {
        if (archive == null || !archive.isAbsolute())
            throw new SecurityException("resource archive path is not absolute");
        return resourceArchiveIdentity(Os.lstat(archive.getAbsolutePath()),
                Os.getxattr(archive.getAbsolutePath(), "security.selinux"));
    }

    private static void verifyResourceArchive(Context cameraContext, File archive, Owner owner,
            String expectedSha, String expectedIdentity) throws Exception {
        if (!RESOURCE_CONTAINER_SHA.equals(expectedSha) || !validResourceArchiveIdentity(expectedIdentity))
            throw new SecurityException("standalone resource archive SHA/stat pin is malformed");
        File canonicalCache = checkedCacheDirectory(cameraContext);
        File checked = checkedContextInput(cameraContext.getCacheDir(), canonicalCache,
                archive.getAbsolutePath(), RESOURCE_CONTAINER_NAME);
        if (!checked.equals(archive.getAbsoluteFile()))
            throw new SecurityException("standalone resource archive path changed after context binding");
        StructStat before = Os.lstat(archive.getAbsolutePath());
        if (!isRegular(before) || before.st_uid != owner.uid || before.st_gid != owner.gid
                || (before.st_mode & 07777) != 0444 || before.st_size != RESOURCE_CONTAINER_SIZE
                || before.st_nlink != 1)
            throw new SecurityException("standalone resource archive owner/mode/size/link contract mismatch");
        requireContext(archive, owner);
        byte[] context = Os.getxattr(archive.getAbsolutePath(), "security.selinux");
        if (!expectedIdentity.equals(resourceArchiveIdentity(before, context)))
            throw new SecurityException("standalone resource archive identity changed after root staging");
        FileDescriptor descriptor = Os.open(archive.getAbsolutePath(),
                OsConstants.O_RDONLY | OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW, 0);
        try {
            StructStat opened = Os.fstat(descriptor);
            if (!same(identity(before), identity(opened)) || !expectedIdentity.equals(
                    resourceArchiveIdentity(opened, Os.getxattr(archive.getAbsolutePath(), "security.selinux"))))
                throw new SecurityException("standalone resource archive descriptor/path identity mismatch");
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = new FileInputStream(descriptor)) {
                byte[] buffer = new byte[65536];
                for (int n; (n = input.read(buffer)) != -1;) digest.update(buffer, 0, n);
            }
            if (!RESOURCE_CONTAINER_SHA.equals(hex(digest.digest())))
                throw new SecurityException("standalone resource archive SHA mismatch");
            StructStat after = Os.lstat(archive.getAbsolutePath());
            byte[] afterContext = Os.getxattr(archive.getAbsolutePath(), "security.selinux");
            if (!same(identity(before), identity(after))
                    || !expectedIdentity.equals(resourceArchiveIdentity(after, afterContext)))
                throw new SecurityException("standalone resource archive changed during read");
        } finally { try { Os.close(descriptor); } catch (Throwable ignored) { } }
    }

    static File checkedCacheDirectory(Context cameraContext) throws Exception {
        if (cameraContext == null || !CAMERA_PACKAGE.equals(cameraContext.getPackageName())
                || !CAMERA_ACTIVITY.equals(cameraContext.getClass().getName())
                || cameraContext.getApplicationInfo().uid != Process.myUid())
            throw new SecurityException("resource carrier requires the current Camera Activity Context");
        File supplied = cameraContext.getCacheDir();
        File canonical = canonicalContextCachePath(supplied);
        StructStat suppliedStat = Os.lstat(supplied.getAbsolutePath());
        StructStat canonicalStat = Os.lstat(canonical.getAbsolutePath());
        if (!isDirectory(suppliedStat) || !isDirectory(canonicalStat)
                || suppliedStat.st_uid != Process.myUid() || canonicalStat.st_uid != Process.myUid()
                || suppliedStat.st_dev != canonicalStat.st_dev || suppliedStat.st_ino != canonicalStat.st_ino)
            throw new SecurityException("Camera Context cache identity changed during canonicalization");
        return canonical;
    }

    private static File requireCanonicalCacheDirectory(File supplied) throws Exception {
        if (supplied == null || !supplied.isAbsolute() || !supplied.equals(supplied.getCanonicalFile()))
            throw new SecurityException("internal Camera cache path is not canonical");
        return supplied;
    }

    private static void requireDirectory(StructStat stat, Owner owner, long expectedGid, int mode, String name) {
        if (!isDirectory(stat) || stat.st_uid != owner.uid || !groupMatches(stat.st_gid, expectedGid)
                || (stat.st_mode & 07777) != mode)
            throw new SecurityException(name + " owner/group/mode/type mismatch: expected uid:gid="
                    + owner.uid + ":" + expectedGid + " actual=" + stat.st_uid + ":" + stat.st_gid
                    + " mode=" + Integer.toOctalString(stat.st_mode & 07777));
    }

    private static void requireIdentity(File path, Identity expected, Owner owner, long expectedGid,
                                        int mode, String name) throws ErrnoException {
        StructStat stat = Os.lstat(path.getAbsolutePath());
        requireDirectory(stat, owner, expectedGid, mode, name);
        if (!same(expected, identity(stat)))
            throw new SecurityException(name + " device/inode/owner identity changed");
        requireContext(path, owner);
    }

    private static void requireFileStat(File file, StructStat stat, Owner owner, int mode, long size)
            throws ErrnoException {
        if (!isRegular(stat) || stat.st_uid != owner.uid || stat.st_gid != owner.fileGid
                || (stat.st_mode & 07777) != mode || stat.st_size != size || stat.st_nlink != 1)
            throw new SecurityException("file owner/group/mode/size/nlink mismatch: " + file.getName()
                    + " expected uid:gid=" + owner.uid + ":" + owner.fileGid + " actual="
                    + stat.st_uid + ":" + stat.st_gid + " mode=" + Integer.toOctalString(stat.st_mode & 07777)
                    + " size=" + stat.st_size + " expectedSize=" + size + " nlink=" + stat.st_nlink);
        requireContext(file, owner);
    }

    private static void requireAssetIdentity(File file, Identity expected, Owner owner, int index)
            throws ErrnoException {
        StructStat stat = Os.lstat(file.getAbsolutePath());
        requireFileStat(file, stat, owner, 0444, SIZES[index]);
        if (!same(expected, identity(stat)))
            throw new SecurityException("ready asset device/inode/owner identity changed: " + file.getName());
    }

    private static void verifyStat(File file, Identity expected, Owner owner, int mode, long size)
            throws ErrnoException {
        StructStat stat = Os.lstat(file.getAbsolutePath());
        if (!same(expected, identity(stat)))
            throw new SecurityException("Created file device/inode/owner identity mismatch: " + file.getName());
        requireFileStat(file, stat, owner, mode, size);
    }

    private static void requireContext(File path, Owner owner) throws ErrnoException {
        byte[] context = Os.getxattr(path.getAbsolutePath(), "security.selinux");
        if (!MessageDigest.isEqual(owner.context, context))
            throw new SecurityException("SELinux context differs from Camera cache: " + path.getName());
    }

    private static void outputSyncMetadata(File path) throws ErrnoException {
        FileDescriptor fd = Os.open(path.getAbsolutePath(), OsConstants.O_RDONLY | OsConstants.O_CLOEXEC, 0);
        try { Os.fsync(fd); }
        finally { Os.close(fd); }
    }

    private static void fsyncDirectory(File path) throws ErrnoException {
        FileDescriptor fd = Os.open(path.getAbsolutePath(),
                OsConstants.O_RDONLY | OsConstants.O_NOFOLLOW | OsConstants.O_CLOEXEC, 0);
        try { Os.fsync(fd); }
        finally { Os.close(fd); }
    }

    private static void cleanupOwned(File file, Identity expected, Owner owner) {
        if (file == null || expected == null) return;
        try {
            StructStat stat = Os.lstat(file.getAbsolutePath());
            if (isRegular(stat) && stat.st_nlink == 1 && cleanupIdentityMatches(stat.st_uid, stat.st_gid,
                    expected.uid, expected.gid, owner.uid) && same(expected, identity(stat))) {
                requireContext(file, owner);
                Os.remove(file.getAbsolutePath());
                if (file.getParentFile() != null) fsyncDirectory(file.getParentFile());
            }
        } catch (Throwable ignored) { }
    }

    private static void removeDirectoryIfSame(File dir, Identity expected, Owner owner) {
        if (dir == null || expected == null) return;
        try {
            StructStat stat = Os.lstat(dir.getAbsolutePath());
            if (isDirectory(stat) && cleanupIdentityMatches(stat.st_uid, stat.st_gid,
                    expected.uid, expected.gid, owner.uid) && same(expected, identity(stat))) {
                requireContext(dir, owner);
                Os.remove(dir.getAbsolutePath());
                if (dir.getParentFile() != null) fsyncDirectory(dir.getParentFile());
            }
        } catch (Throwable ignored) { }
    }

    private static Identity identity(StructStat stat) {
        return new Identity(stat.st_dev, stat.st_ino, stat.st_uid, stat.st_gid);
    }
    private static boolean same(Identity a, Identity b) { return a != null && b != null && a.dev == b.dev && a.ino == b.ino; }
    private static boolean isDirectory(StructStat stat) { return (stat.st_mode & OsConstants.S_IFMT) == OsConstants.S_IFDIR; }
    private static boolean isRegular(StructStat stat) { return (stat.st_mode & OsConstants.S_IFMT) == OsConstants.S_IFREG; }
    static boolean groupMatches(long actual, long expected) { return actual == expected; }
    static boolean cleanupIdentityMatches(long actualUid, long actualGid, long createdUid,
                                          long createdGid, long expectedUid) {
        return actualUid == expectedUid && createdUid == expectedUid && actualGid == createdGid;
    }

    private static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder(bytes.length * 2);
        for (byte b : bytes) out.append(String.format(Locale.ROOT, "%02x", b & 255));
        return out.toString();
    }

    private static final class Owner {
        final long uid, gid, fileGid;
        final byte[] context;
        Owner(long uid, long gid, long fileGid, byte[] context) {
            this.uid = uid; this.gid = gid; this.fileGid = fileGid; this.context = context.clone();
        }
    }

    private static final class Identity {
        final long dev, ino, uid, gid;
        Identity(long dev, long ino, long uid, long gid) {
            this.dev = dev; this.ino = ino; this.uid = uid; this.gid = gid;
        }
    }

    private static final class PathIdentity {
        final File path;
        final Identity identity;
        PathIdentity(File path, Identity identity) { this.path = path; this.identity = identity; }
    }

    private static final class ReadySnapshot {
        final String rootPath, stagePath;
        final File carrier;
        final Identity rootIdentity, ownerIdentity, lockIdentity, stageIdentity, stageOwnerIdentity, readyIdentity;
        final Identity[] assetIdentities;
        final byte[] manifest;
        ReadySnapshot(File root, File stage, File carrier, Identity rootIdentity, Identity ownerIdentity,
                Identity lockIdentity, Identity stageIdentity, Identity stageOwnerIdentity,
                Identity readyIdentity, Identity[] assetIdentities, byte[] manifest,
                Context context, ClassLoader loader)
                throws Exception {
            this.rootPath = root.getCanonicalPath();
            this.stagePath = stage.getCanonicalPath();
            this.carrier = carrier;
            this.rootIdentity = rootIdentity;
            this.ownerIdentity = ownerIdentity;
            this.lockIdentity = lockIdentity;
            this.stageIdentity = stageIdentity;
            this.stageOwnerIdentity = stageOwnerIdentity;
            this.readyIdentity = readyIdentity;
            this.assetIdentities = assetIdentities.clone();
            this.manifest = manifest.clone();
            this.context = new WeakReference<>(context);
            this.loader = new WeakReference<>(loader);
        }
        final WeakReference<Context> context;
        final WeakReference<ClassLoader> loader;
        boolean isBoundTo(Context candidateContext, ClassLoader candidateLoader) {
            return sameSnapshotBinding(context.get(), loader.get(), candidateContext, candidateLoader)
                    && candidateContext.getClass().getClassLoader() == candidateLoader;
        }
    }

    private static final class PrepareLock implements AutoCloseable {
        final File path;
        final Identity identity;
        final FileOutputStream stream;
        final FileLock lock;
        PrepareLock(File path, Identity identity, FileOutputStream stream, FileLock lock) {
            this.path = path;
            this.identity = identity;
            this.stream = stream;
            this.lock = lock;
        }
        @Override public void close() throws IOException {
            try { lock.release(); }
            finally { stream.close(); }
        }
    }
}
