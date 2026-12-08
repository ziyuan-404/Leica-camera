package com.kobbin.leicaflavor.compat;

import com.kobbin.leicaflavor.compat.callbacks.XC_LoadPackage.LoadPackageParam;

public interface IXposedHookLoadPackage {
    void handleLoadPackage(LoadPackageParam param) throws Throwable;
}
