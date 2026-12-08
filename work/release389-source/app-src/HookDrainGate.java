package com.kobbin.leicaflavor;

/** Counts every entered hook callback, including callbacks arriving after close begins. */
final class HookDrainGate {
    private boolean accepting = true;
    private int inFlight;

    synchronized boolean enter() {
        if (inFlight == Integer.MAX_VALUE) throw new IllegalStateException("observer callback counter overflow");
        inFlight++;
        return accepting;
    }

    synchronized void beginClose() {
        accepting = false;
        if (inFlight == 0) notifyAll();
    }

    synchronized void leave() {
        if (inFlight <= 0) throw new IllegalStateException("observer callback underflow");
        inFlight--;
        if (inFlight == 0) notifyAll();
    }

    synchronized boolean awaitDrained(long timeoutMillis) {
        long deadline = System.nanoTime() + timeoutMillis * 1000000L;
        while (inFlight != 0) {
            long left = deadline - System.nanoTime();
            if (left <= 0) return false;
            try { wait(Math.max(1L, left / 1000000L)); }
            catch (InterruptedException error) { Thread.currentThread().interrupt(); return false; }
        }
        return true;
    }

    synchronized int inFlight() { return inFlight; }
    synchronized boolean accepting() { return accepting; }
}
