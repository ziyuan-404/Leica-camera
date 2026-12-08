package com.kobbin.leicaflavor.compat;

import java.lang.reflect.Constructor;
import java.lang.reflect.Member;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public final class XposedBridge {
    private XposedBridge() {}

    public static void log(String message) {
        Bridge.backend().log(message, null);
    }

    public static void log(Throwable error) {
        Bridge.backend().log(error == null ? "null" : error.toString(), error);
    }

    public static XC_MethodHook.Unhook hookMethod(Member member, XC_MethodHook callback) {
        if (member == null || callback == null) throw new NullPointerException();
        if (!(member instanceof Method) && !(member instanceof Constructor<?>))
            throw new IllegalArgumentException("Only methods and constructors can be hooked: " + member);
        if (member instanceof Method && Modifier.isAbstract(member.getModifiers()))
            throw new IllegalArgumentException("Cannot hook abstract method: " + member);
        XC_MethodHook.Unhook unhook = Bridge.backend().hook(member, callback);
        if (unhook == null) throw new IllegalStateException("Backend returned no hook handle: " + member);
        return unhook;
    }

    public static Set<XC_MethodHook.Unhook> hookAllMethods(Class<?> type, String methodName,
                                                            XC_MethodHook callback) {
        if (type == null || methodName == null || callback == null) throw new NullPointerException();
        List<Method> matches = new ArrayList<>();
        for (Method method : type.getDeclaredMethods()) {
            if (!methodName.equals(method.getName())) continue;
            if (Modifier.isAbstract(method.getModifiers()))
                throw new IllegalArgumentException("Cannot hook abstract method: " + method);
            matches.add(method);
        }
        Set<XC_MethodHook.Unhook> result = new LinkedHashSet<>();
        for (Method method : matches) result.add(hookMethod(method, callback));
        return result;
    }

    public static Set<XC_MethodHook.Unhook> hookAllConstructors(Class<?> type, XC_MethodHook callback) {
        if (type == null || callback == null) throw new NullPointerException();
        Set<XC_MethodHook.Unhook> result = new LinkedHashSet<>();
        for (Constructor<?> constructor : type.getDeclaredConstructors())
            result.add(hookMethod(constructor, callback));
        return result;
    }

    public static Object invokeOriginalMethod(Member member, Object receiver, Object[] args) throws Throwable {
        if (member == null) throw new NullPointerException("member");
        return Bridge.backend().invokeOriginal(member, receiver, args == null ? new Object[0] : args);
    }
}
