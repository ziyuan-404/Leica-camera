package com.kobbin.leicaflavor.compat;

import java.lang.reflect.Member;

/** Framework-neutral operations used by the shared camera/editor logic. */
public interface HookBackend {
    XC_MethodHook.Unhook hook(Member member, XC_MethodHook callback);

    Object invokeOriginal(Member member, Object receiver, Object[] args) throws Throwable;

    void log(String message, Throwable error);
}
