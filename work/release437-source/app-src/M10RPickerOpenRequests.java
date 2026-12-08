package com.kobbin.leicaflavor;

import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.Map;
import java.util.WeakHashMap;

/** One cancellable, weakly-owned picker-open request per Camera Activity. */
final class M10RPickerOpenRequests {
    static final long TIMEOUT_MILLIS = 30_000L;

    enum ResourceStage { ARCHIVE, CARRIER }

    interface Scheduler {
        boolean postDelayed(Runnable callback, long delayMillis);
        void removeCallbacks(Runnable callback);
    }

    interface TimeoutListener { void onTimeout(Request request); }

    static final class Request {
        private final WeakReference<Object> activity;
        private final WeakReference<Object> picker;
        private final WeakReference<Object> button;
        private final WeakReference<Object> module;
        private final WeakReference<Object> loader;
        private final String archivePath;
        private Runnable timeoutCallback;
        private final java.util.EnumSet<ResourceStage> resourceHandoffs =
                java.util.EnumSet.noneOf(ResourceStage.class);

        private Request(Object activity, Object picker, Object button, Object module,
                Object loader, String archivePath) {
            this.activity = new WeakReference<>(activity);
            this.picker = new WeakReference<>(picker);
            this.button = new WeakReference<>(button);
            this.module = new WeakReference<>(module);
            this.loader = new WeakReference<>(loader);
            this.archivePath = archivePath;
        }

        Object activity() { return activity.get(); }
        Object picker() { return picker.get(); }
        Object button() { return button.get(); }
        Object module() { return module.get(); }
        Object loader() { return loader.get(); }
        String archivePath() { return archivePath; }

        boolean claimResourceHandoff(ResourceStage stage) {
            return resourceHandoffs.add(stage);
        }

        boolean matches(Object expectedActivity, Object expectedPicker, Object expectedButton,
                Object expectedModule, Object expectedLoader, String expectedArchivePath) {
            return activity.get() == expectedActivity && picker.get() == expectedPicker
                    && button.get() == expectedButton && module.get() == expectedModule
                    && loader.get() == expectedLoader
                    && (archivePath == null ? expectedArchivePath == null : archivePath.equals(expectedArchivePath));
        }
    }

    static final class Registration {
        final Request request;
        final boolean created;
        private Registration(Request request, boolean created) {
            this.request = request;
            this.created = created;
        }
    }

    private final Map<Object, Request> pending = new WeakHashMap<>();
    private final Scheduler scheduler;
    private final TimeoutListener timeoutListener;

    M10RPickerOpenRequests(Scheduler scheduler, TimeoutListener timeoutListener) {
        if (scheduler == null || timeoutListener == null) throw new IllegalArgumentException("callbacks required");
        this.scheduler = scheduler;
        this.timeoutListener = timeoutListener;
    }

    synchronized Registration register(Object activity, Object picker, Object button, Object module,
            Object loader, String archivePath) {
        if (activity == null || picker == null || button == null || module == null || loader == null)
            throw new IllegalArgumentException("picker owner references required");
        Request previous = pending.get(activity);
        if (previous != null && previous.matches(activity, picker, button, module, loader, archivePath))
            return new Registration(previous, false);
        if (previous != null) {
            pending.remove(activity);
            scheduler.removeCallbacks(previous.timeoutCallback);
        }
        Request request = new Request(activity, picker, button, module, loader, archivePath);
        request.timeoutCallback = () -> expire(request);
        pending.put(activity, request);
        if (!scheduler.postDelayed(request.timeoutCallback, TIMEOUT_MILLIS)) {
            pending.remove(activity);
            throw new IllegalStateException("picker-open timeout could not be scheduled");
        }
        return new Registration(request, true);
    }

    synchronized Request get(Object activity) { return pending.get(activity); }

    synchronized boolean isEmpty() { return pending.isEmpty(); }

    synchronized boolean isCurrent(Object activity, Request request) {
        return activity != null && request != null && pending.get(activity) == request;
    }

    boolean cancel(Object activity, Request expected) {
        if (activity == null || expected == null) return false;
        synchronized (this) {
            if (pending.get(activity) != expected) return false;
            pending.remove(activity);
        }
        scheduler.removeCallbacks(expected.timeoutCallback);
        return true;
    }

    void cancel(Object activity) {
        if (activity == null) return;
        Request request;
        synchronized (this) { request = pending.remove(activity); }
        if (request != null) scheduler.removeCallbacks(request.timeoutCallback);
    }

    void cancelAll() {
        ArrayList<Request> requests;
        synchronized (this) {
            requests = new ArrayList<>(pending.values());
            pending.clear();
        }
        for (Request request : requests) scheduler.removeCallbacks(request.timeoutCallback);
    }

    private void expire(Request request) {
        Object activity = request.activity();
        synchronized (this) {
            if (activity == null || pending.get(activity) != request) return;
            pending.remove(activity);
        }
        timeoutListener.onTimeout(request);
    }
}
