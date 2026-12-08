package com.kobbin.leicaflavor;

import android.app.Application;
import android.os.Build;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedHelpers;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

/** Lets the stock registration call see its own Legendary capability on supported devices. */
final class EditorTaskHistory {
    private static final String MAIN_PROCESS = "com.miui.mediaeditor";
    private static final String PREVIOUS_CONTEXT_EXTRA =
            "com.kobbin.leicaflavor.EditorTaskHistory.previousContext.v307";
    private static final Set<String> SUPPORTED_DEVICES = Collections.unmodifiableSet(new HashSet<>(Arrays.asList(
            "pudding", "pandora", "popsicle", "myron")));
    private static final ThreadLocal<RegistrationContext> REGISTRATION_CONTEXT = new ThreadLocal<>();

    private EditorTaskHistory() {}

    private static final class RegistrationContext {
        final RegistrationContext previous;
        boolean eligible;
        boolean gateConsumed;
        boolean gateOverridden;
        boolean previousSavedToParam;
        String preflight = "unknown";

        RegistrationContext(RegistrationContext previous) {
            this.previous = previous;
        }
    }

    static boolean inScope(String processName, String device) {
        return MAIN_PROCESS.equals(processName) && SUPPORTED_DEVICES.contains(device);
    }

    private static void restoreContext(RegistrationContext previous) {
        if (previous == null) REGISTRATION_CONTEXT.remove();
        else REGISTRATION_CONTEXT.set(previous);
    }

    private static boolean legendaryFactoryPresent(ClassLoader loader, boolean current) {
        Class<?> featureClass = XposedHelpers.findClass(current ? "t50.i" : "s50.i", loader);
        Object legendary = XposedHelpers.getStaticObjectField(featureClass, "b");
        if (!(legendary instanceof Enum)
                || !"LEGENDARY".equals(((Enum<?>) legendary).name())) {
            throw new IllegalStateException("Legendary enum field changed");
        }

        Class<?> registryClass = XposedHelpers.findClass(current ? "t50.j" : "s50.j", loader);
        Object rawRegistry = XposedHelpers.getStaticObjectField(registryClass, "a");
        if (!(rawRegistry instanceof Map)) {
            throw new IllegalStateException("task registry type changed");
        }
        return ((Map<?, ?>) rawRegistry).containsKey(legendary);
    }

    private static boolean originalRegionAllows(ClassLoader loader, boolean current) {
        Object value = XposedHelpers.callStaticMethod(
                XposedHelpers.findClass(current ? "b3.r" : "com.market.sdk.utils.a", loader),
                current ? "h" : "a");
        return Boolean.TRUE.equals(value);
    }

    static boolean consumeGate(RegistrationContext context, boolean hasThrowable,
                               Object result, boolean factoryMissing) {
        if (context == null || !context.eligible || context.gateConsumed || hasThrowable) {
            return false;
        }
        context.gateConsumed = true;
        context.eligible = false;
        return Boolean.FALSE.equals(result) && factoryMissing;
    }

    static void install(final ClassLoader loader) {
        install(loader, false);
    }

    static void install(final ClassLoader loader, final boolean current) {
        String device = current ? PhysicalIdentity.actual(Build.DEVICE) : Build.DEVICE;
        if (!inScope(Application.getProcessName(), device)) {
            return;
        }
        try {
            XposedHelpers.findAndHookMethod(current ? "st.a" : "rt.a", loader, "g", new XC_MethodHook() {
                @Override
                protected void afterHookedMethod(MethodHookParam param) {
                    RegistrationContext context = REGISTRATION_CONTEXT.get();
                    if (context == null || param.hasThrowable()) {
                        return;
                    }
                    if (current && context.gateOverridden) {
                        param.setResult(Boolean.TRUE);
                        return;
                    }
                    if (!context.eligible || context.gateConsumed) {
                        return;
                    }

                    if (!Boolean.FALSE.equals(param.getResult())) {
                        consumeGate(context, false, param.getResult(), false);
                        return;
                    }

                    try {
                        boolean factoryMissing = !legendaryFactoryPresent(loader, current);
                        if (consumeGate(context, false, param.getResult(), factoryMissing)) {
                            param.setResult(Boolean.TRUE);
                            context.gateOverridden = true;
                            log("native_gate_override");
                        }
                    } catch (Throwable error) {
                        consumeGate(context, false, param.getResult(), false);
                        log("native_gate_check_failed=" + error.getClass().getSimpleName());
                    }
                }
            });
            XposedHelpers.findAndHookMethod(current ? "gw.c" : "fw.d", loader, "a", new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) {
                    beginRegistration(param, loader, current);
                }

                @Override
                protected void afterHookedMethod(MethodHookParam param) {
                    finishRegistration(param, loader, current);
                }
            });
            log("hooks_installed");
        } catch (Throwable error) {
            log("hook_failed=" + error.getClass().getSimpleName());
        }
    }

    private static void beginRegistration(XC_MethodHook.MethodHookParam param, ClassLoader loader, boolean current) {
        RegistrationContext previous = REGISTRATION_CONTEXT.get();
        RegistrationContext context = new RegistrationContext(previous);
        REGISTRATION_CONTEXT.set(context);
        try {
            param.setObjectExtra(PREVIOUS_CONTEXT_EXTRA, previous);
            context.previousSavedToParam = true;
        } catch (Throwable error) {
            context.preflight = "failed";
            log("preflight_context_failed=" + error.getClass().getSimpleName());
            return;
        }

        try {
            String device = current ? PhysicalIdentity.actual(Build.DEVICE) : Build.DEVICE;
            if (!inScope(Application.getProcessName(), device)) {
                context.preflight = "out_of_scope";
                return;
            }
            if (!originalRegionAllows(loader, current)) {
                context.preflight = "region_blocked";
                return;
            }
            boolean factoryPresent = legendaryFactoryPresent(loader, current);
            if (factoryPresent) {
                context.preflight = "factory_present";
                return;
            }
            context.preflight = "factory_missing";
            context.eligible = true;
        } catch (Throwable error) {
            context.preflight = "failed";
            context.eligible = false;
            log("preflight_failed=" + error.getClass().getSimpleName());
        }
    }

    private static void finishRegistration(XC_MethodHook.MethodHookParam param, ClassLoader loader, boolean current) {
        RegistrationContext context = REGISTRATION_CONTEXT.get();
        RegistrationContext previous = context == null ? null : context.previous;
        if (context != null && context.previousSavedToParam) {
            try {
                Object saved = param.getObjectExtra(PREVIOUS_CONTEXT_EXTRA);
                if (saved == null || saved instanceof RegistrationContext) {
                    previous = (RegistrationContext) saved;
                }
            } catch (Throwable ignored) {
                // The per-call context also retains its parent for cleanup.
            }
        }

        try {
            if (context == null) {
                log("native_registration context_missing");
            } else if (param.hasThrowable()) {
                log("native_registration preflight=" + context.preflight
                        + " gate_override=" + context.gateOverridden + " result=method_threw");
            } else {
                boolean factoryPresent = legendaryFactoryPresent(loader, current);
                log("native_registration preflight=" + context.preflight
                        + " gate_override=" + context.gateOverridden
                        + " factory_after=" + (factoryPresent ? "present" : "absent"));
            }
        } catch (Throwable error) {
            log("native_registration_status_failed=" + error.getClass().getSimpleName());
        } finally {
            restoreContext(previous);
            try {
                param.setObjectExtra(PREVIOUS_CONTEXT_EXTRA, null);
            } catch (Throwable ignored) {
                // Thread-local cleanup is independent of Xposed extra storage.
            }
        }
    }

    private static void log(String state) {
        android.util.Log.i("LeicaTaskHistory", state);
    }

    public static void main(String[] args) {
        if (!inScope(MAIN_PROCESS, "pudding")
                || !inScope(MAIN_PROCESS, "pandora")
                || !inScope(MAIN_PROCESS, "popsicle")
                || !inScope(MAIN_PROCESS, "myron")
                || inScope("com.miui.mediaeditor:editor_service", "pudding")
                || inScope(MAIN_PROCESS, "nezha")) {
            throw new AssertionError("editor task history scope");
        }

        RegistrationContext outer = new RegistrationContext(null);
        outer.eligible = true;
        REGISTRATION_CONTEXT.set(outer);
        RegistrationContext inner = new RegistrationContext(outer);
        REGISTRATION_CONTEXT.set(inner);
        if (REGISTRATION_CONTEXT.get() != inner) {
            throw new AssertionError("nested registration context entry");
        }
        restoreContext(inner.previous);
        if (REGISTRATION_CONTEXT.get() != outer) {
            throw new AssertionError("nested registration context restore");
        }

        AtomicReference<Boolean> childSawContext = new AtomicReference<>(Boolean.TRUE);
        Thread child = new Thread(() -> childSawContext.set(REGISTRATION_CONTEXT.get() != null));
        child.start();
        try {
            child.join();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new AssertionError("thread isolation self-check interrupted", error);
        }
        if (!Boolean.FALSE.equals(childSawContext.get()) || REGISTRATION_CONTEXT.get() != outer) {
            throw new AssertionError("registration context thread isolation");
        }
        restoreContext(null);

        RegistrationContext gate = new RegistrationContext(null);
        gate.eligible = true;
        if (!consumeGate(gate, false, Boolean.FALSE, true)
                || gate.eligible || !gate.gateConsumed
                || consumeGate(gate, false, Boolean.FALSE, true)) {
            throw new AssertionError("single native gate consumption");
        }
        RegistrationContext throwingGate = new RegistrationContext(null);
        throwingGate.eligible = true;
        if (consumeGate(throwingGate, true, null, true) || !throwingGate.eligible) {
            throw new AssertionError("throwing native gate must remain untouched");
        }
        System.out.println("PASS: editor task history scope, nested context, gate consumption and thread isolation checks");
    }
}
