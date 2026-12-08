package com.kobbin.leicaflavor;

import com.kobbin.leicaflavor.compat.Bridge;
import com.kobbin.leicaflavor.compat.ModernBackend;
import com.kobbin.leicaflavor.compat.callbacks.XC_LoadPackage.LoadPackageParam;
import android.content.pm.ApplicationInfo;
import java.io.File;
import io.github.libxposed.api.XposedModule;
import io.github.libxposed.api.XposedModuleInterface;

/** libxposed API102 entry; it does not reference or load the legacy backend. */
public final class ModernEntry extends XposedModule {
    private volatile String processName;
    private volatile ModernBackend backend;

    @Override
    public void onModuleLoaded(XposedModuleInterface.ModuleLoadedParam param) {
        if (param == null || param.isSystemServer()) return;
        try {
            ApplicationInfo info = getModuleApplicationInfo();
            if (info != null && "com.kobbin.leicaflavor".equals(info.packageName) && info.sourceDir != null) {
                File archive = new File(info.sourceDir);
                if (archive.isAbsolute()) LeicaFlavor.setModuleArchivePath(archive.getAbsolutePath());
            }
        } catch (Throwable ignored) { }
        processName = param.getProcessName();
        backend = new ModernBackend(this);
    }

    @Override
    public void onPackageReady(XposedModuleInterface.PackageReadyParam param) {
        if (param == null || backend == null || processName == null) return;
        String packageName = param.getPackageName();
        if (!Bridge.isScopedPackage(packageName)) return;

        LoadPackageParam callback = new LoadPackageParam();
        callback.packageName = packageName;
        callback.processName = processName;
        callback.classLoader = param.getClassLoader();
        callback.appInfo = param.getApplicationInfo();
        callback.isFirstApplication = param.isFirstPackage();
        try {
            Bridge.dispatch(backend, callback, new LeicaFlavor());
        } catch (Throwable error) {
            try {
                log(6, "LeicaCompat", "Modern entry dispatch failed for " + packageName, error);
            } catch (Throwable ignored) {
                // A logging failure must not replace the module dispatch failure.
            }
        }
    }
}
