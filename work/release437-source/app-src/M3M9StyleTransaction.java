package com.kobbin.leicaflavor;

/** Applies a mode-256 value through the original component setter, readback, then J7. */
final class M3M9StyleTransaction {
    interface Store { String read() throws Exception; void write(String value) throws Exception; }
    interface Navigator { void navigate() throws Exception; }
    static final class Result {
        final String before, target, readback, outcome, detail;
        Result(String before, String target, String readback, String outcome, String detail) {
            this.before=before; this.target=target; this.readback=readback; this.outcome=outcome; this.detail=detail;
        }
    }
    private M3M9StyleTransaction() {}
    static boolean allowed(String value) { return "M3".equals(value) || "M10R".equals(value) || "M9".equals(value); }

    static Result select(Store store, String target, Navigator navigator) {
        if (store == null || navigator == null || !allowed(target))
            return new Result("unknown", target, "unknown", "rejected-no-write", "invalid-input");
        final String before;
        try { before=store.read(); }
        catch (Throwable error) { return new Result("unknown", target, "unknown", "rejected-no-write", "read-before:"+kind(error)); }
        if (!allowed(before)) return new Result("unknown", target, "unknown", "rejected-no-write", "unsupported-before-value");
        if (before.equals(target)) return new Result(before,target,before,"same-value-no-write","apply-not-called");
        try {
            store.write(target);
            String after=store.read();
            if (!target.equals(after)) return restore(store,before,target,"target-readback-mismatch");
            try {
                navigator.navigate();
                return new Result(before,target,after,"applied","original-setter-called;readback-matched;J7-returned");
            } catch (Throwable error) { return restore(store,before,target,"navigation:"+kind(error)); }
        } catch (Throwable error) { return restore(store,before,target,"write-or-readback:"+kind(error)); }
    }
    private static Result restore(Store store,String before,String target,String cause) {
        try {
            store.write(before);
            String restored=store.read();
            if (before.equals(restored)) return new Result(before,target,restored,"restored-after-failure",cause+";original-setter-restored;readback-matched");
            return new Result(before,target,restored,"rollback-unconfirmed",cause+";restore-readback-mismatch");
        } catch (Throwable error) { return new Result(before,target,safeRead(store),"rollback-unconfirmed",cause+";restore:"+kind(error)); }
    }
    private static String safeRead(Store store) { try { String value=store.read(); return allowed(value)?value:"unknown"; } catch (Throwable ignored) { return "unknown"; } }
    private static String kind(Throwable error) { return error==null?"unknown":error.getClass().getSimpleName(); }
}
