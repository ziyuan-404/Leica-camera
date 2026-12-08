package com.kobbin.leicaflavor.compat;

import com.kobbin.leicaflavor.compat.callbacks.XC_LoadPackage.LoadPackageParam;
import java.util.HashMap;
import java.util.Map;

/** Selects one backend per shared module loader and prevents duplicate business installation. */
public final class Bridge {
    public static final String CAMERA_PACKAGE = "com.android.camera";
    public static final String EDITOR_PACKAGE = "com.miui.mediaeditor";

    private static volatile HookBackend activeBackend;
    private static final Map<InstallKey, InstallState> INSTALLS = new HashMap<>();

    private Bridge() {}

    public static boolean isScopedPackage(String packageName) {
        return CAMERA_PACKAGE.equals(packageName) || EDITOR_PACKAGE.equals(packageName);
    }

    public static boolean dispatch(HookBackend backend, LoadPackageParam param,
                                   IXposedHookLoadPackage handler) throws Throwable {
        if (backend == null || param == null || handler == null || !isScopedPackage(param.packageName)
                || param.processName == null || param.classLoader == null) return false;

        synchronized (Bridge.class) {
            if (activeBackend == null) activeBackend = backend;
            else if (activeBackend.getClass() != backend.getClass()) return false;

            InstallKey key = new InstallKey(param.packageName, param.processName, param.classLoader);
            if (INSTALLS.containsKey(key)) return false;
            INSTALLS.put(key, InstallState.INSTALLING);
            try {
                handler.handleLoadPackage(param);
                INSTALLS.put(key, InstallState.INSTALLED);
                return true;
            } catch (Throwable error) {
                INSTALLS.put(key, InstallState.FAILED);
                throw error;
            }
        }
    }

    static HookBackend backend() {
        HookBackend backend = activeBackend;
        if (backend == null) throw new IllegalStateException("Hook backend not installed");
        return backend;
    }

    private enum InstallState { INSTALLING, INSTALLED, FAILED }

    private static final class InstallKey {
        final String packageName;
        final String processName;
        final ClassLoader loader;

        InstallKey(String packageName, String processName, ClassLoader loader) {
            this.packageName = packageName;
            this.processName = processName;
            this.loader = loader;
        }

        @Override
        public boolean equals(Object other) {
            if (!(other instanceof InstallKey)) return false;
            InstallKey key = (InstallKey) other;
            return loader == key.loader && packageName.equals(key.packageName)
                    && processName.equals(key.processName);
        }

        @Override
        public int hashCode() {
            int result = packageName.hashCode();
            result = 31 * result + processName.hashCode();
            return 31 * result + System.identityHashCode(loader);
        }
    }
}
