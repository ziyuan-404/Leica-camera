package com.kobbin.leicaflavor.compat;

import java.lang.reflect.Member;
import java.util.HashMap;
import java.util.Map;

/** Narrow callback contract used by the existing Leica camera/editor hooks. */
public class XC_MethodHook {
    public static final int PRIORITY_DEFAULT = 50;
    public static final int PRIORITY_HIGHEST = 10000;
    public static final int PRIORITY_LOWEST = -10000;

    public final int priority;

    public XC_MethodHook() {
        this(PRIORITY_DEFAULT);
    }

    public XC_MethodHook(int priority) {
        this.priority = priority;
    }

    protected void beforeHookedMethod(MethodHookParam param) throws Throwable {}

    protected void afterHookedMethod(MethodHookParam param) throws Throwable {}

    public static final class MethodHookParam {
        public Member method;
        public Object thisObject;
        public Object[] args;

        private Object result;
        private Throwable throwable;
        private boolean returnEarly;
        private final Map<String, Object> extras = new HashMap<>();
        private ExtraAccess extraAccess;

        MethodHookParam(Member method, Object thisObject, Object[] args) {
            this.method = method;
            this.thisObject = thisObject;
            this.args = args;
        }

        public Object getResult() {
            return result;
        }

        public void setResult(Object result) {
            this.result = result;
            this.throwable = null;
            this.returnEarly = true;
        }

        public Throwable getThrowable() {
            return throwable;
        }

        public boolean hasThrowable() {
            return throwable != null;
        }

        public void setThrowable(Throwable throwable) {
            this.result = null;
            this.throwable = throwable;
            this.returnEarly = true;
        }

        public Object getResultOrThrowable() throws Throwable {
            if (throwable != null) throw throwable;
            return result;
        }

        public Object getObjectExtra(String key) {
            if (extras.containsKey(key)) return extras.get(key);
            return extraAccess == null ? null : extraAccess.get(key);
        }

        public void setObjectExtra(String key, Object value) {
            extras.put(key, value);
            if (extraAccess != null) extraAccess.set(key, value);
        }

        boolean isReturnEarly() {
            return returnEarly;
        }

        Object resultValue() {
            return result;
        }

        Throwable throwableValue() {
            return throwable;
        }

        void restoreBeforeFailure() {
            this.result = null;
            this.throwable = null;
            this.returnEarly = false;
        }

        void restoreOutcome(Object result, Throwable throwable) {
            this.result = result;
            this.throwable = throwable;
        }

        void loadLegacyOutcome(Object result, Throwable throwable) {
            this.result = result;
            this.throwable = throwable;
            this.returnEarly = false;
        }

        void setExtraAccess(ExtraAccess access) {
            this.extraAccess = access;
        }

    }

    interface ExtraAccess {
        Object get(String key);
        void set(String key, Object value);
    }

    public static final class Unhook {
        private final Member member;
        private final XC_MethodHook callback;
        private final Runnable action;
        private boolean unhooked;

        Unhook(Member member, XC_MethodHook callback, Runnable action) {
            this.member = member;
            this.callback = callback;
            this.action = action;
        }

        public Member getHookedMethod() {
            return member;
        }

        public XC_MethodHook getCallback() {
            return callback;
        }

        public synchronized void unhook() {
            if (unhooked) return;
            action.run();
            unhooked = true;
        }
    }
}
