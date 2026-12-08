package com.kobbin.leicaflavor;

import android.os.Handler;
import android.system.Os;
import com.android.camera.Camera;
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class StyleResourceRecoveryTest {
    private static void check(boolean condition, String detail) {
        if (!condition) throw new AssertionError(detail);
    }
    private static void awaitIdle() throws Exception {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(7);
        while (!M10RResourceArchiveBootstrap.workerIdle() && System.nanoTime() < deadline) Thread.sleep(5);
        check(M10RResourceArchiveBootstrap.workerIdle(), "archive worker failed to become idle");
    }
    private static void blockNextOpen(Path path) {
        Os.openEntered = new CountDownLatch(1);
        Os.openAllowed = new CountDownLatch(1);
        Os.blockedPath = path;
    }
    private static void runCallback() throws Exception {
        Runnable callback = Handler.callbacks.poll(10, TimeUnit.SECONDS);
        check(callback != null, "expected worker completion callback");
        callback.run();
    }
    public static void main(String[] args) throws Exception {
        Path root = Paths.get(args[0]).toRealPath();
        Path cache = Files.createDirectory(root.resolve("cache"));
        Os.chmod(cache.toString(), 02771);
        Path archive = cache.resolve(M10RResourceArchiveBootstrap.archiveName());
        Path marker = cache.resolve(M10RResourceArchiveBootstrap.readyName());
        String module = root.resolve("module.apk").toString();
        Files.copy(Paths.get(args[1]), archive);
        Os.chmod(archive.toString(), 0444);
        String verifiedArchiveIdentity = M10RResourceCarrier.resourceArchiveIdentity(archive.toFile());
        Camera old = new Camera(cache.toFile());
        Camera next = new Camera(cache.toFile());
        ClassLoader loader = Camera.class.getClassLoader();
        M10RPickerOpenRequests state = new M10RPickerOpenRequests(new M10RPickerOpenRequests.Scheduler() {
            public boolean postDelayed(Runnable callback, long delay) { return true; }
            public void removeCallbacks(Runnable callback) {}
        }, request -> { throw new AssertionError("unexpected timeout"); });
        M10RPickerOpenRequests.Request replaced = state.register(next, new Object(), new Object(), new Object(), loader, module).request;
        M10RPickerOpenRequests.Request current = state.register(next, new Object(), new Object(), new Object(), loader, module).request;
        check(!state.isCurrent(next, replaced), "obsolete request remained current");
        int[] steps = {0, 0, 0};
        blockNextOpen(archive);
        M10RResourceArchiveBootstrap.prepareAsync(old, module, loader);
        check(Os.openEntered.await(5, TimeUnit.SECONDS), "old archive worker did not enter");
        M10RResourceArchiveBootstrap.invalidate(old, loader);
        M10RResourceArchiveBootstrap.prepareAsync(next, module, loader, () -> steps[0]++);
        M10RResourceArchiveBootstrap.prepareAsync(next, module, loader, () -> {
            check(state.isCurrent(next, current), "archive reopened stale request");
            check(current.claimResourceHandoff(M10RPickerOpenRequests.ResourceStage.ARCHIVE), "archive token not available");
            check(!current.claimResourceHandoff(M10RPickerOpenRequests.ResourceStage.ARCHIVE), "archive token reused");
            steps[1]++;
            M10RResourceArchiveBootstrap.prepareAsync(next, module, loader);
        });
        Os.openAllowed.countDown();
        runCallback();
        runCallback();
        check(steps[0] == 0 && steps[1] == 1, "archive did not deliver exactly the newest request");
        check(M10RLegendStylePanel.archives == 1, "old Activity got ready notification");
        M10RResourceArchiveBootstrap.ResourceArchive ready = M10RResourceArchiveBootstrap.readyArchive(next, module, loader);
        check(ready != null && verifiedArchiveIdentity.equals(ready.identity), "archive identity changed on recovery");
        check(Files.readString(marker).equals(M10RResourceArchiveBootstrap.readyManifest(ready.identity)), "wrong recovered marker");
        check((Os.lstat(marker.toString()).st_mode & 07777) == 0444, "marker must be read-only");
        check(!state.isCurrent(next, replaced), "replaced request became active");
        System.out.println("PASS verified archive recovered, exact identity preserved and stale worker handed to newest picker");

        M10RResourceArchiveBootstrap.prepareAsync(next, module, loader, () -> {
            throw new AssertionError("archive retry leaked into carrier stage");
        });
        runCallback();
        check(M10RLegendStylePanel.archives == 2 && M10RLegendStylePanel.carriers == 0,
                "archive became ready between picker lookups without returning to panel");
        System.out.println("PASS archive-ready race returns to panel before carrier stage");

        blockNextOpen(archive);
        M10RResourceCarrier.prepareAsync(old, archive.toString(), M10RResourceArchiveBootstrap.archiveSha256(), ready.identity, loader);
        check(Os.openEntered.await(5, TimeUnit.SECONDS), "old carrier worker did not enter");
        M10RResourceCarrier.invalidate(old, loader);
        M10RResourceCarrier.prepareAsync(next, archive.toString(), M10RResourceArchiveBootstrap.archiveSha256(), ready.identity, loader, () -> {
            check(state.isCurrent(next, current), "carrier reopened stale request");
            check(current.claimResourceHandoff(M10RPickerOpenRequests.ResourceStage.CARRIER), "same request lost carrier token after archive work");
            check(!current.claimResourceHandoff(M10RPickerOpenRequests.ResourceStage.CARRIER), "carrier token reused");
            steps[2]++;
            M10RResourceCarrier.prepareAsync(next, archive.toString(), M10RResourceArchiveBootstrap.archiveSha256(), ready.identity, loader);
        });
        Os.openAllowed.countDown();
        runCallback();
        runCallback();
        File carrier = M10RResourceCarrier.readyFile(next, loader);
        check(steps[2] == 1 && M10RLegendStylePanel.carriers == 1 && carrier != null && carrier.length() == 95696515L,
                "carrier not ready for latest Activity");
        System.out.println("PASS same request recovered both workers in order with one handoff per stage");

        M10RResourceArchiveBootstrap.invalidate(next, loader);
        Files.delete(archive);
        byte[] markerBytes = Files.readAllBytes(marker);
        M10RResourceArchiveBootstrap.prepareAsync(next, module, loader);
        awaitIdle();
        check(!Files.exists(archive) && java.util.Arrays.equals(markerBytes, Files.readAllBytes(marker)), "orphan marker was changed");
        Files.delete(marker);
        Files.write(archive, new byte[] {1,2,3});
        Os.chmod(archive.toString(), 0600);
        M10RResourceArchiveBootstrap.prepareAsync(next, module, loader);
        awaitIdle();
        check(!Files.exists(marker) && java.util.Arrays.equals(new byte[] {1,2,3}, Files.readAllBytes(archive)), "incomplete archive was changed");
        Files.copy(Paths.get(args[1]), archive, StandardCopyOption.REPLACE_EXISTING);
        try (java.io.RandomAccessFile edit = new java.io.RandomAccessFile(archive.toFile(), "rw")) { edit.writeByte(0); }
        Os.chmod(archive.toString(), 0444);
        M10RResourceArchiveBootstrap.prepareAsync(next, module, loader);
        awaitIdle();
        check(!Files.exists(marker) && Files.size(archive) == M10RResourceArchiveBootstrap.archiveSize(), "wrong-SHA archive was accepted or changed");
        Files.copy(Paths.get(args[1]), archive, StandardCopyOption.REPLACE_EXISTING);
        Os.chmod(archive.toString(), 0444);
        Os.wrongOwner = archive;
        M10RResourceArchiveBootstrap.prepareAsync(next, module, loader);
        awaitIdle();
        check(!Files.exists(marker) && Files.exists(archive), "wrong-owner archive was accepted or removed");
        Os.wrongOwner = null;
        Os.wrongLabel = archive;
        M10RResourceArchiveBootstrap.prepareAsync(next, module, loader);
        awaitIdle();
        check(!Files.exists(marker) && Files.exists(archive), "wrong-label archive was accepted or removed");
        Os.wrongLabel = null;
        Files.delete(archive);
        Files.createSymbolicLink(archive, Paths.get(args[1]).toRealPath());
        M10RResourceArchiveBootstrap.prepareAsync(next, module, loader);
        awaitIdle();
        check(!Files.exists(marker) && Files.isSymbolicLink(archive), "symlinked archive accepted or removed");
        check(Handler.callbacks.isEmpty(), "rejection should not signal readiness");
        check(state.cancel(next, current) && !state.isCurrent(next, current), "canceled request became active");
        System.out.println("PASS orphan marker, short, wrong-SHA, wrong-owner, wrong-label and symlinked archives preserved and refused");
    }
}
