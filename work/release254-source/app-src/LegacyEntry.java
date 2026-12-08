package com.kobbin.leicaflavor;

import com.kobbin.leicaflavor.compat.Bridge;
import com.kobbin.leicaflavor.compat.LegacyBackend;
import com.kobbin.leicaflavor.compat.callbacks.XC_LoadPackage.LoadPackageParam;
import de.robv.android.xposed.IXposedHookLoadPackage;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

/** Legacy API82 entry. Legacy classes are reachable only from this entry/backend pair. */
public final class LegacyEntry implements IXposedHookLoadPackage {
    private final LegacyBackend backend = new LegacyBackend();

    @Override
    public void handleLoadPackage(XC_LoadPackage.LoadPackageParam param) throws Throwable {
        if (param == null || !Bridge.isScopedPackage(param.packageName)) return;
        LoadPackageParam callback = new LoadPackageParam();
        callback.packageName = param.packageName;
        callback.processName = param.processName;
        callback.classLoader = param.classLoader;
        callback.appInfo = param.appInfo;
        callback.isFirstApplication = param.isFirstApplication;
        Bridge.dispatch(backend, callback, new LeicaFlavor());
    }
}
