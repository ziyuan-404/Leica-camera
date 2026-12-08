package com.kobbin.leicaflavor.compat;

import io.github.libxposed.api.XposedInterface;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.Constructor;
import java.lang.reflect.Executable;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Member;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.List;

/** API102 adapter. Its reachable code contains no legacy-Xposed references. */
public final class ModernBackend implements HookBackend {
    private static final String LOG_TAG = "LeicaCompat";
    private static final int LOG_INFO = 4;
    private static final int LOG_ERROR = 6;

    private final XposedModule module;

    public ModernBackend(XposedModule module) {
        if (module == null) throw new NullPointerException("module");
        this.module = module;
    }

    @Override
    public XC_MethodHook.Unhook hook(final Member member, final XC_MethodHook callback) {
        if (!(member instanceof Method) && !(member instanceof Constructor<?>))
            throw new IllegalArgumentException("Only methods and constructors can be hooked: " + member);
        if (callback == null) throw new NullPointerException("callback");
        if (member instanceof Method && Modifier.isAbstract(member.getModifiers()))
            throw new IllegalArgumentException("Cannot hook abstract method: " + member);

        final Executable executable = (Executable) member;
        XposedInterface.HookHandle handle = module.hook(executable)
                .setPriority(callback.priority)
                .setExceptionMode(XposedInterface.ExceptionMode.PASSTHROUGH)
                .intercept(new XposedInterface.Hooker() {
                    @Override
                    public Object intercept(XposedInterface.Chain chain) throws Throwable {
                        return invokeCallback(chain, callback);
                    }
                });
        if (handle == null) throw new IllegalStateException("API102 returned no hook handle: " + member);
        return new XC_MethodHook.Unhook(member, callback, new Runnable() {
            @Override public void run() { handle.unhook(); }
        });
    }

    private Object invokeCallback(XposedInterface.Chain chain, XC_MethodHook callback) throws Throwable {
        Member member = chain.getExecutable();
        boolean constructor = member instanceof Constructor<?>;
        boolean isStatic = member instanceof Method && Modifier.isStatic(member.getModifiers());
        Object initialReceiver = chain.getThisObject();
        List<Object> chainArgs = chain.getArgs();
        Object[] initialArgs = chainArgs.toArray(new Object[chainArgs.size()]);
        XC_MethodHook.MethodHookParam param =
                new XC_MethodHook.MethodHookParam(member, initialReceiver, initialArgs.clone());

        try {
            callback.beforeHookedMethod(param);
        } catch (Throwable callbackError) {
            safeLog("before hook failed for " + member, callbackError);
            // Legacy callback-loop behavior clears only the short-circuit outcome. Mutated
            // arguments, receiver, and extras remain visible to the original call/after callback.
            param.restoreBeforeFailure();
        }

        Object result = null;
        Throwable outcomeError = null;
        boolean shouldProceed = !param.isReturnEarly();
        if (shouldProceed) {
            try {
                result = proceed(chain, param, initialReceiver, isStatic, constructor);
            } catch (Throwable originalError) {
                outcomeError = originalError;
            }
        } else if (param.hasThrowable()) {
            outcomeError = param.getThrowable();
        } else {
            result = param.getResult();
        }

        if (constructor) {
            // API102 defines constructor and void-chain results as null; the constructed receiver
            // is available through the chain for the legacy after-callback shape.
            result = null;
            param.thisObject = chain.getThisObject();
        }
        param.loadLegacyOutcome(result, outcomeError);

        Object originalResult = result;
        Throwable originalError = outcomeError;
        try {
            callback.afterHookedMethod(param);
        } catch (Throwable callbackError) {
            safeLog("after hook failed for " + member, callbackError);
            param.restoreOutcome(originalResult, originalError);
        }

        if (param.hasThrowable()) throw param.getThrowable();
        if (constructor || (member instanceof Method && ((Method) member).getReturnType() == void.class))
            return null;
        return param.getResult();
    }

    private static Object proceed(XposedInterface.Chain chain, XC_MethodHook.MethodHookParam param,
                                  Object originalReceiver, boolean isStatic, boolean constructor) throws Throwable {
        // Always forward the callback's live argument array. Equality checks would lose identity
        // replacements and could invoke user-defined equals() during hook dispatch.
        if (!constructor && !isStatic && param.thisObject != originalReceiver)
            return chain.proceedWith(param.thisObject, param.args);
        return chain.proceed(param.args);
    }

    @Override
    public Object invokeOriginal(Member member, Object receiver, Object[] args) throws Throwable {
        try {
            if (member instanceof Method) {
                Method method = (Method) member;
                return module.getInvoker(method)
                        .setType(XposedInterface.Invoker.Type.ORIGIN)
                        .invoke(receiver, args);
            }
            if (member instanceof Constructor<?>) {
                Constructor<?> constructor = (Constructor<?>) member;
                XposedInterface.CtorInvoker<?> invoker = module.getInvoker(constructor);
                XposedInterface.CtorInvoker<?> origin = invoker.setType(XposedInterface.Invoker.Type.ORIGIN);
                return receiver == null ? origin.newInstance(args) : origin.invoke(receiver, args);
            }
            throw new IllegalArgumentException("Cannot invoke original member: " + member);
        } catch (InvocationTargetException error) {
            throw error.getCause() == null ? error : error.getCause();
        }
    }

    @Override
    public void log(String message, Throwable error) {
        safeLog(message, error);
    }

    private void safeLog(String message, Throwable error) {
        try {
            if (error == null) module.log(LOG_INFO, LOG_TAG, message);
            else module.log(LOG_ERROR, LOG_TAG, message, error);
        } catch (Throwable ignored) {
            // Logging must not replace an original or callback outcome.
        }
    }

}
