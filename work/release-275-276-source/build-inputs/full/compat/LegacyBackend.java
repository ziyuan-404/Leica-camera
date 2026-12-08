package com.kobbin.leicaflavor.compat;

import de.robv.android.xposed.XposedBridge;
import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Member;
import java.lang.reflect.Method;

/** Legacy API adapter. This class is loaded only by LegacyEntry. */
public final class LegacyBackend implements HookBackend {
    @Override
    public XC_MethodHook.Unhook hook(final Member member, final XC_MethodHook callback) {
        if (!(member instanceof Method) && !(member instanceof Constructor<?>))
            throw new IllegalArgumentException("Only methods and constructors can be hooked: " + member);
        if (member instanceof Method && java.lang.reflect.Modifier.isAbstract(member.getModifiers()))
            throw new IllegalArgumentException("Cannot hook abstract method: " + member);
        if (callback == null) throw new NullPointerException("callback");

        de.robv.android.xposed.XC_MethodHook oldCallback =
                new de.robv.android.xposed.XC_MethodHook(callback.priority) {
                    @Override
                    protected void beforeHookedMethod(MethodHookParam oldParam) throws Throwable {
                        XC_MethodHook.MethodHookParam param = adapt(oldParam);
                        try {
                            callback.beforeHookedMethod(param);
                            writeBeforeOutcome(oldParam, param);
                        } finally {
                            oldParam.thisObject = param.thisObject;
                            oldParam.args = param.args;
                        }
                    }

                    @Override
                    protected void afterHookedMethod(MethodHookParam oldParam) throws Throwable {
                        XC_MethodHook.MethodHookParam param = adapt(oldParam);
                        param.loadLegacyOutcome(oldParam.getResult(), oldParam.getThrowable());
                        try {
                            callback.afterHookedMethod(param);
                            writeAfterOutcome(oldParam, param);
                        } finally {
                            oldParam.thisObject = param.thisObject;
                            oldParam.args = param.args;
                        }
                    }
                };
        final de.robv.android.xposed.XC_MethodHook.Unhook oldUnhook = XposedBridge.hookMethod(member, oldCallback);
        return new XC_MethodHook.Unhook(member, callback, new Runnable() {
            @Override public void run() { oldUnhook.unhook(); }
        });
    }

    private static XC_MethodHook.MethodHookParam adapt(
            final de.robv.android.xposed.XC_MethodHook.MethodHookParam oldParam) {
        XC_MethodHook.MethodHookParam param =
                new XC_MethodHook.MethodHookParam(oldParam.method, oldParam.thisObject, oldParam.args);
        param.setExtraAccess(new XC_MethodHook.ExtraAccess() {
            @Override public Object get(String key) { return oldParam.getObjectExtra(key); }
            @Override public void set(String key, Object value) { oldParam.setObjectExtra(key, value); }
        });
        return param;
    }

    private static void writeBeforeOutcome(de.robv.android.xposed.XC_MethodHook.MethodHookParam oldParam,
                                           XC_MethodHook.MethodHookParam param) {
        if (param.hasThrowable()) oldParam.setThrowable(param.getThrowable());
        else if (param.isReturnEarly()) oldParam.setResult(param.getResult());
    }

    private static void writeAfterOutcome(de.robv.android.xposed.XC_MethodHook.MethodHookParam oldParam,
                                          XC_MethodHook.MethodHookParam param) {
        if (param.hasThrowable()) oldParam.setThrowable(param.getThrowable());
        else oldParam.setResult(param.getResult());
    }

    @Override
    public Object invokeOriginal(Member member, Object receiver, Object[] args) throws Throwable {
        try {
            return XposedBridge.invokeOriginalMethod(member, receiver, args);
        } catch (InvocationTargetException error) {
            throw error.getCause() == null ? error : error.getCause();
        }
    }

    @Override
    public void log(String message, Throwable error) {
        if (error == null) XposedBridge.log(message);
        else XposedBridge.log(error);
    }
}
