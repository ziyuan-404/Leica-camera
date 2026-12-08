package com.kobbin.leicaflavor;

import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

/** Default-off adapter for the original module-256 component snapshot and C1 setter. */
final class M10RComponent256Byte3Producer {
    static final boolean CANDIDATE_INTEGRATION_ENABLED = true;
    private static final String PACKAGE = "com.android.camera";
    private static final String CAMERA_SHA = "a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0";
    private static final int COMPONENT_MODE = 256;
    private static final String M10R = "M10R";
    private static final String SCOPE_EXTRA = "m10r-component256-scope-t59";
    private static final String DRAIN_EXTRA = "m10r-component256-drain-t64";
    private static final String SETTER_EXTRA = "m10r-component256-setter-t59";
    private static final String SETTER_DRAIN_EXTRA = "m10r-component256-setter-drain-t64";
    private static final String T3_TRACE_EXTRA = "m10r-component256-t3-trace-t73";
    private static final int T3_LOG_BUDGET = 8;
    private static int t3Logs;
    private static final ThreadLocal<Deque<Scope>> SCOPES = new ThreadLocal<>();
    private static final List<XC_MethodHook.Unhook> HOOKS = new ArrayList<>();
    private static final HookDrainGate DRAIN = new HookDrainGate();
    private static final long DRAIN_TIMEOUT_MS = 5000L;

    private static ClassLoader installedLoader;
    private static Policy installedPolicy;
    private static boolean closing, closeConfirmed;

    private M10RComponent256Byte3Producer() {}

    static synchronized boolean install(ClassLoader loader, String packageName,
            String processName, String actualCameraSha, boolean requested) {
        if (!CANDIDATE_INTEGRATION_ENABLED || !requested || closing || closeConfirmed
                || !targetAllowed(packageName, processName, actualCameraSha) || loader == null)
            return false;
        if (!HOOKS.isEmpty()) return installedLoader == loader;

        List<XC_MethodHook.Unhook> staged = new ArrayList<>();
        try {
            Class<?> cameraClass = Class.forName("com.android.camera.Camera", false, loader);
            Class<?> deviceClass = Class.forName("T3.c", false, loader);
            Class<?> adapterClass = Class.forName("j6.k", false, loader);
            Class<?> componentClass = Class.forName("r2.A", false, loader);
            Class<?> componentBaseClass = Class.forName("com.android.camera.data.data.c", false, loader);
            Class<?> configClass = Class.forName("j9.C1", false, loader);
            Class<?> wrapperClass = Class.forName("ga.C0", false, loader);
            Class<?> keyHolderClass = Class.forName("ga.x0", false, loader);
            for (Class<?> type : new Class<?>[]{cameraClass, deviceClass, adapterClass, componentClass,
                    componentBaseClass, configClass, wrapperClass, keyHolderClass}) {
                if (type.getClassLoader() != loader) return false;
            }
            if (!"com.android.camera.Camera".equals(cameraClass.getName())
                    || !adapterClass.isInterface()
                    || !componentBaseClass.isAssignableFrom(componentClass)) return false;

            Method deviceMethod = deviceClass.getDeclaredMethod("d", adapterClass);
            Method moduleIdMethod = deviceClass.getDeclaredMethod("getModuleId");
            Method getter = componentBaseClass.getDeclaredMethod("getComponentValue", int.class);
            Method inheritedGetter = componentClass.getMethod("getComponentValue", int.class);
            Method setter = configClass.getDeclaredMethod("a", wrapperClass, Object.class);
            if (deviceMethod.getReturnType() != void.class
                    || moduleIdMethod.getReturnType() != int.class
                    || getter.getReturnType() != String.class
                    || !inheritedGetter.equals(getter)
                    || setter.getReturnType() != void.class
                    || !Modifier.isFinal(deviceMethod.getModifiers())
                    || !Modifier.isFinal(setter.getModifiers())
                    || !Modifier.isSynchronized(setter.getModifiers())) return false;

            Field keyField = keyHolderClass.getDeclaredField("f0");
            if (keyField.getType() != wrapperClass || !Modifier.isStatic(keyField.getModifiers())
                    || !Modifier.isFinal(keyField.getModifiers())) return false;
            Object legendKey = keyField.get(null);
            if (legendKey == null || legendKey.getClass() != wrapperClass) return false;

            final Policy policy = new Policy(deviceClass, adapterClass, componentClass,
                    configClass, wrapperClass, legendKey);
            installedPolicy = policy;
            staged.add(XposedBridge.hookMethod(deviceMethod, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam param) {
                    boolean entered = false;
                    boolean held = false;
                    Scope scope = null;
                    try {
                        boolean accepting = DRAIN.enter();
                        entered = true;
                        param.setObjectExtra(DRAIN_EXTRA, Boolean.TRUE);
                        held = true;
                        if (!accepting || closing) return;
                        param.setObjectExtra(T3_TRACE_EXTRA, Boolean.TRUE);
                        if (param.args == null || param.args.length != 1) return;
                        scope = policy.begin(param.thisObject, param.args[0]);
                        if (scope == null) return;
                        pushScope(scope);
                        param.setObjectExtra(SCOPE_EXTRA, scope);
                    } catch (Throwable ignored) {
                        if (entered && !held) DRAIN.leave();
                        if (scope != null) {
                            try { policy.close(scope); } finally { popScope(scope); }
                        }
                        // The original T3.c.d call continues untouched.
                    }
                }

                @Override protected void afterHookedMethod(MethodHookParam param) {
                    try {
                        Scope scope = invocationScope(param.getObjectExtra(SCOPE_EXTRA));
                        if (scope != null && scope.device == param.thisObject) policy.close(scope);
                    } catch (Throwable ignored) {
                    } finally {
                        try {
                            if (Boolean.TRUE.equals(param.getObjectExtra(T3_TRACE_EXTRA))) logT3Scope();
                        } catch (Throwable ignored) {}
                        try {
                            Object token = param.getObjectExtra(SCOPE_EXTRA);
                            if (token instanceof Scope) popScope((Scope) token);
                        } catch (Throwable ignored) {}
                        try {
                            if (Boolean.TRUE.equals(param.getObjectExtra(DRAIN_EXTRA))) DRAIN.leave();
                        } catch (Throwable ignored) {
                            // An unproven callback drain keeps transport attached.
                        }
                    }
                }
            }));
            staged.add(XposedBridge.hookMethod(getter, new XC_MethodHook() {
                @Override protected void afterHookedMethod(MethodHookParam param) {
                    Scope scope = null;
                    boolean entered = false;
                    try {
                        boolean accepting = DRAIN.enter();
                        entered = true;
                        if (!accepting || closing) return;
                        scope = currentScope();
                        if (scope == null || param.args == null || param.args.length != 1
                                || !(param.args[0] instanceof Integer)) return;
                        boolean hasThrowable = param.hasThrowable();
                        Object result = hasThrowable ? null : param.getResult();
                        policy.observeGetter(scope, param.thisObject, ((Integer) param.args[0]).intValue(),
                                result, hasThrowable);
                    } catch (Throwable ignored) {
                        if (scope != null) policy.invalidateSnapshot(scope);
                        // Never replace the original getter result or throwable.
                    } finally {
                        if (entered) DRAIN.leave();
                    }
                }
            }));
            staged.add(XposedBridge.hookMethod(setter, new XC_MethodHook() {
                @Override protected void beforeHookedMethod(MethodHookParam param) {
                    boolean entered = false;
                    boolean held = false;
                    Scope scope = null;
                    try {
                        boolean accepting = DRAIN.enter();
                        entered = true;
                        param.setObjectExtra(SETTER_DRAIN_EXTRA, Boolean.TRUE);
                        held = true;
                        if (!accepting || closing) return;
                        policy.recordSetterHook();
                        scope = currentScope();
                        if (param.args == null || param.args.length != 2) return;
                        if (policy.reserveSetter(scope, param.thisObject, param.args[0], param.args[1])) {
                            if (!M10RDeviceSupport.ready()) {
                                policy.cancelSetter(scope);
                                param.args[1] = Byte.valueOf((byte) 1);
                                return;
                            }
                            param.setObjectExtra(SETTER_EXTRA, scope);
                            param.args[1] = Byte.valueOf((byte) 3);
                        }
                    } catch (Throwable ignored) {
                        policy.cancelSetter(scope);
                        if (entered && !held) DRAIN.leave();
                    }
                }

                @Override protected void afterHookedMethod(MethodHookParam param) {
                    try {
                        Object token = param.getObjectExtra(SETTER_EXTRA);
                        if (token instanceof Scope) policy.completeSetter((Scope) token);
                    } catch (Throwable ignored) {
                        // Never replace the original setter result or throwable.
                    }
                    try {
                        if (Boolean.TRUE.equals(param.getObjectExtra(SETTER_DRAIN_EXTRA))) DRAIN.leave();
                    } catch (Throwable ignored) {
                        // An unproven callback drain keeps transport attached.
                    }
                    // Do not alter the original setter result or throwable.
                }
            }));

            installedLoader = loader;
            HOOKS.addAll(staged);
            return true;
        } catch (Throwable ignored) {
            List<XC_MethodHook.Unhook> remaining = new ArrayList<>();
            for (int i = staged.size() - 1; i >= 0; i--) {
                try { staged.get(i).unhook(); } catch (Throwable ignoredUnhook) { remaining.add(staged.get(i)); }
            }
            if (!remaining.isEmpty()) {
                HOOKS.addAll(remaining);
                installedLoader = loader;
            }
            return false;
        }
    }

    static synchronized boolean close() {
        if (closeConfirmed) return true;
        closing = true;
        DRAIN.beginClose();
        List<XC_MethodHook.Unhook> remaining = new ArrayList<>();
        for (int i = HOOKS.size() - 1; i >= 0; i--) {
            XC_MethodHook.Unhook hook = HOOKS.get(i);
            try { hook.unhook(); } catch (Throwable ignored) { remaining.add(hook); }
        }
        HOOKS.clear();
        for (int i = remaining.size() - 1; i >= 0; i--) HOOKS.add(remaining.get(i));
        if (!DRAIN.awaitDrained(DRAIN_TIMEOUT_MS) || !HOOKS.isEmpty() || DRAIN.inFlight() != 0) return false;
        installedLoader = null;
        closeConfirmed = true;
        return true;
    }

    static synchronized boolean isClosed() {
        return closing && closeConfirmed && HOOKS.isEmpty() && installedLoader == null
                && DRAIN.inFlight() == 0;
    }

    static synchronized boolean hasHooksInstalled() {
        return !HOOKS.isEmpty() || DRAIN.inFlight() != 0;
    }

    static synchronized String diagnosticReceipt() {
        return installedPolicy == null ? Policy.emptyReceipt() : installedPolicy.diagnosticReceipt();
    }

    private static synchronized void logT3Scope() {
        if (t3Logs >= T3_LOG_BUDGET || installedPolicy == null) return;
        t3Logs++;
        android.util.Log.i("LeicaFlavor", "M10R_T3_SCOPE " + installedPolicy.diagnosticReceipt());
    }

    static boolean targetAllowed(String packageName, String processName, String cameraSha) {
        return PACKAGE.equals(packageName) && PACKAGE.equals(processName) && CAMERA_SHA.equals(cameraSha);
    }

    static void pushScope(Scope scope) {
        Deque<Scope> stack = SCOPES.get();
        if (stack == null) {
            stack = new ArrayDeque<>();
            SCOPES.set(stack);
        }
        stack.push(scope);
    }

    static Scope currentScope() {
        Deque<Scope> stack = SCOPES.get();
        return stack == null || stack.isEmpty() ? null : stack.peek();
    }

    static Scope invocationScope(Object token) {
        return token instanceof Scope ? (Scope) token : null;
    }

    static void popScope(Scope scope) {
        Deque<Scope> stack = SCOPES.get();
        if (stack == null) return;
        if (stack.peek() == scope) stack.pop();
        else stack.removeFirstOccurrence(scope);
        if (stack.isEmpty()) SCOPES.remove();
    }

    static final class Policy {
        private enum RejectReason {
            NONE,
            GETTER_SNAPSHOT_NOT_M10R,
            SETTER_ALREADY_RESERVED_OR_CONSUMED,
            WRONG_CONFIG_CLASS,
            WRONG_LEGEND_KEY_IDENTITY,
            WRONG_KEY_CLASS,
            WRONG_VALUE_TYPE,
            WRONG_BYTE_VALUE
        }

        private final Class<?> deviceClass;
        private final Class<?> adapterClass;
        private final Class<?> componentClass;
        private final Class<?> configClass;
        private final Class<?> wrapperClass;
        private final Object legendKey;
        private int t3MethodCalls;
        private int validT3Scopes;
        private int rejectedT3Scopes;
        private String lastT3Reason = "NONE";
        private int unrelatedMode256GetterCalls;
        private int exactComponentM10RSnapshotReads;
        private int exactComponentRejectedSnapshotReads;
        private int c1SetterHookHits;
        private int c1SetterOutOfScope;
        private int c1SetterInScope;
        private int byte3RewriteAttempts;
        private int scopedSetterRejects;
        private RejectReason lastRejectReason = RejectReason.NONE;

        Policy(Class<?> deviceClass, Class<?> adapterClass, Class<?> componentClass,
                Class<?> configClass, Class<?> wrapperClass, Object legendKey) {
            if (deviceClass == null || adapterClass == null || componentClass == null
                    || configClass == null || wrapperClass == null
                    || legendKey == null || legendKey.getClass() != wrapperClass)
                throw new IllegalArgumentException("invalid exact T59 class/key contract");
            this.deviceClass = deviceClass;
            this.adapterClass = adapterClass;
            this.componentClass = componentClass;
            this.configClass = configClass;
            this.wrapperClass = wrapperClass;
            this.legendKey = legendKey;
        }

        synchronized Scope begin(Object device, Object adapter) {
            t3MethodCalls = increment(t3MethodCalls);
            if (device == null || device.getClass() != deviceClass) {
                rejectedT3Scopes = increment(rejectedT3Scopes);
                lastT3Reason = "WRONG_DEVICE_CLASS";
                return null;
            }
            if (adapter == null || !adapterClass.isInstance(adapter)) {
                rejectedT3Scopes = increment(rejectedT3Scopes);
                lastT3Reason = "WRONG_ADAPTER";
                return null;
            }
            validT3Scopes = increment(validT3Scopes);
            lastT3Reason = "SCOPE_OPEN";
            return new Scope(this, device, Thread.currentThread());
        }

        synchronized void observeGetter(Scope scope, Object component, int mode, Object result, boolean hasThrowable) {
            if (!active(scope) || mode != COMPONENT_MODE) return;
            if (component == null || component.getClass() != componentClass) {
                unrelatedMode256GetterCalls = increment(unrelatedMode256GetterCalls);
                return;
            }
            if (hasThrowable || !(result instanceof String) || !M10R.equals(result)) {
                scope.m10rSnapshot = false;
                exactComponentRejectedSnapshotReads = increment(exactComponentRejectedSnapshotReads);
                return;
            }
            scope.m10rSnapshot = true;
            exactComponentM10RSnapshotReads = increment(exactComponentM10RSnapshotReads);
        }

        synchronized void recordSetterHook() {
            c1SetterHookHits = increment(c1SetterHookHits);
        }

        synchronized boolean reserveSetter(Scope scope, Object config, Object key, Object value) {
            if (!active(scope)) {
                c1SetterOutOfScope = increment(c1SetterOutOfScope);
                return false;
            }
            c1SetterInScope = increment(c1SetterInScope);
            if (!scope.m10rSnapshot) return reject(RejectReason.GETTER_SNAPSHOT_NOT_M10R);
            if (scope.setterReserved || scope.setterConsumed) return reject(RejectReason.SETTER_ALREADY_RESERVED_OR_CONSUMED);
            if (config == null || config.getClass() != configClass) return reject(RejectReason.WRONG_CONFIG_CLASS);
            if (key != legendKey) return reject(RejectReason.WRONG_LEGEND_KEY_IDENTITY);
            if (key == null || key.getClass() != wrapperClass) return reject(RejectReason.WRONG_KEY_CLASS);
            if (value == null || value.getClass() != Byte.class) return reject(RejectReason.WRONG_VALUE_TYPE);
            byte current = ((Byte) value).byteValue();
            if (current != 1 && current != 3) return reject(RejectReason.WRONG_BYTE_VALUE);
            scope.setterReserved = true;
            byte3RewriteAttempts = increment(byte3RewriteAttempts);
            return true;
        }

        synchronized void completeSetter(Scope scope) {
            if (scope != null && scope.owner == this && scope.setterReserved) {
                scope.setterReserved = false;
                scope.setterConsumed = true;
            }
        }

        synchronized void cancelSetter(Scope scope) {
            if (scope != null && scope.owner == this) scope.setterReserved = false;
        }

        synchronized void invalidateSnapshot(Scope scope) {
            if (scope != null && scope.owner == this) scope.m10rSnapshot = false;
        }

        synchronized void close(Scope scope) {
            if (scope != null && scope.owner == this) {
                lastT3Reason = scope.setterConsumed ? "M10R_STYLE3_RESTORED"
                        : scope.m10rSnapshot ? "M10R_WITHOUT_BYTE1_SETTER" : "NO_M10R_SNAPSHOT";
                scope.active = false;
                scope.m10rSnapshot = false;
                scope.setterReserved = false;
            }
        }

        synchronized String diagnosticReceipt() {
            return "{\"schema\":\"t73-component256-producer-v1\",\"t3MethodCalls\":"
                    + t3MethodCalls + ",\"validT3Scopes\":" + validT3Scopes
                    + ",\"rejectedT3Scopes\":" + rejectedT3Scopes + ",\"lastT3Reason\":\""
                    + lastT3Reason + "\",\"unrelatedMode256GetterCalls\":" + unrelatedMode256GetterCalls
                    + ",\"exactComponentM10RSnapshotReads\":" + exactComponentM10RSnapshotReads
                    + ",\"exactComponentRejectedSnapshotReads\":" + exactComponentRejectedSnapshotReads
                    + ",\"c1SetterHookHits\":" + c1SetterHookHits
                    + ",\"c1SetterOutOfScope\":" + c1SetterOutOfScope
                    + ",\"c1SetterInScope\":" + c1SetterInScope
                    + ",\"byte3RewriteAttempts\":" + byte3RewriteAttempts
                    + ",\"scopedSetterRejects\":" + scopedSetterRejects
                    + ",\"lastRejectReason\":\"" + lastRejectReason.name() + "\"}";
        }

        static String emptyReceipt() {
            return "{\"schema\":\"t73-component256-producer-v1\",\"t3MethodCalls\":0,\"validT3Scopes\":0"
                    + ",\"rejectedT3Scopes\":0,\"lastT3Reason\":\"NONE\",\"unrelatedMode256GetterCalls\":0,\"exactComponentM10RSnapshotReads\":0"
                    + ",\"exactComponentRejectedSnapshotReads\":0,\"c1SetterHookHits\":0"
                    + ",\"c1SetterOutOfScope\":0,\"c1SetterInScope\":0,\"byte3RewriteAttempts\":0"
                    + ",\"scopedSetterRejects\":0,\"lastRejectReason\":\"NONE\"}";
        }

        private boolean reject(RejectReason reason) {
            scopedSetterRejects = increment(scopedSetterRejects);
            lastRejectReason = reason;
            return false;
        }

        private static int increment(int value) { return value < 255 ? value + 1 : 255; }

        private boolean active(Scope scope) {
            return scope != null && scope.owner == this && scope.active
                    && scope.ownerThread == Thread.currentThread();
        }
    }

    static final class Scope {
        private final Policy owner;
        private final Object device;
        private final Thread ownerThread;
        private boolean m10rSnapshot;
        private boolean setterReserved;
        private boolean setterConsumed;
        private boolean active = true;

        private Scope(Policy owner, Object device, Thread ownerThread) {
            this.owner = owner;
            this.device = device;
            this.ownerThread = ownerThread;
        }
    }
}
