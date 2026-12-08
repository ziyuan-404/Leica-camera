package com.kobbin.leicaflavor;

import java.lang.ref.WeakReference;

/** Policy for one user zoom tap during a single OFF mode rebuild. */
final class OffZoomTapGate {
    static final long OFF_WINDOW_MS = 1200L;
    static final long INTENT_TTL_MS = 1800L;
    static final int MODE = 256;

    enum Decision { WAIT, REPLAY, DROP }

    private long generation;
    private long offStartedAt = Long.MIN_VALUE;
    private int offStyle;
    private boolean capturedThisOff;
    private Intent pending;

    synchronized long beginOff(int style, long now) {
        generation++;
        offStyle = style;
        offStartedAt = now;
        capturedThisOff = false;
        pending = null;
        return generation;
    }

    synchronized long generation() { return generation; }

    synchronized boolean inOffWindow(int style, long now) {
        return style == offStyle && offStartedAt != Long.MIN_VALUE
                && now >= offStartedAt && now - offStartedAt <= OFF_WINDOW_MS;
    }

    synchronized Intent capture(Object activity, Object owner, Object toggle, Object child,
            int style, int mode, float ratio, int initialIndex, long now, boolean blocked) {
        if (activity == null || owner == null || toggle == null || child == null || !blocked
                || mode != MODE || style != offStyle || !inOffWindow(style, now)
                || capturedThisOff || pending != null || !finitePositive(ratio)) return null;
        Intent intent = new Intent(generation, activity, owner, toggle, child, style, ratio,
                initialIndex, now, now + INTENT_TTL_MS);
        pending = intent;
        capturedThisOff = true;
        return intent;
    }

    synchronized Decision inspect(Intent intent, Object activity, Object currentOwner,
            int style, int mode, long now, boolean ownerValid, boolean moduleReady,
            boolean gateReady, boolean alreadyAtTarget) {
        if (pending != intent || intent == null || intent.generation != generation
                || intent.activity.get() != activity || activity == null
                || style != intent.style || mode != MODE || offStyle != intent.style
                || now < intent.capturedAt || now > intent.expiresAt) {
            clearIfPending(intent);
            return Decision.DROP;
        }
        if (alreadyAtTarget) {
            pending = null;
            return Decision.DROP;
        }
        if (currentOwner == null || !ownerValid || !moduleReady || !gateReady) return Decision.WAIT;
        return Decision.REPLAY;
    }

    synchronized boolean consume(Intent intent, Object activity, Object currentOwner,
            int style, int mode, long now) {
        if (pending != intent || intent == null || intent.generation != generation
                || intent.activity.get() != activity || activity == null
                || style != intent.style || mode != MODE || offStyle != intent.style
                || now < intent.capturedAt || now > intent.expiresAt) return false;
        if (currentOwner == null) return false;
        pending = null;
        return true;
    }

    synchronized void cancel() {
        generation++;
        offStartedAt = Long.MIN_VALUE;
        offStyle = 0;
        capturedThisOff = false;
        pending = null;
    }

    synchronized boolean isPending(Intent intent) { return intent != null && pending == intent; }

    synchronized Intent pendingFor(Object activity, int style, float ratio) {
        return pending != null && pending.activity.get() == activity && pending.style == style
                && near(pending.ratio, ratio) ? pending : null;
    }

    synchronized boolean dropHandled(Intent intent) {
        if (intent == null || pending != intent || intent.generation != generation) return false;
        pending = null;
        return true;
    }

    private void clearIfPending(Intent intent) {
        if (pending == intent) pending = null;
    }

    private static boolean finitePositive(float value) {
        return !Float.isNaN(value) && !Float.isInfinite(value) && value > 0.0f;
    }

    private static boolean near(float a, float b) {
        return !Float.isNaN(a) && !Float.isInfinite(a) && Math.abs(a - b) <= 0.0001f;
    }

    static final class Intent {
        final long generation, capturedAt, expiresAt;
        final int style, initialIndex;
        final float ratio;
        final WeakReference<Object> activity, originalOwner, originalToggle, originalChild;

        Intent(long generation, Object activity, Object owner, Object toggle, Object child,
                int style, float ratio, int initialIndex, long capturedAt, long expiresAt) {
            this.generation = generation;
            this.activity = new WeakReference<Object>(activity);
            this.originalOwner = new WeakReference<Object>(owner);
            this.originalToggle = new WeakReference<Object>(toggle);
            this.originalChild = new WeakReference<Object>(child);
            this.style = style;
            this.ratio = ratio;
            this.initialIndex = initialIndex;
            this.capturedAt = capturedAt;
            this.expiresAt = expiresAt;
        }
    }
}
