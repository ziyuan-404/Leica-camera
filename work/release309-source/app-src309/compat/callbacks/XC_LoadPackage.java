package com.kobbin.leicaflavor.compat.callbacks;

import android.content.pm.ApplicationInfo;

/** Small callback DTO; it deliberately has no framework superclass or API references. */
public final class XC_LoadPackage {
    private XC_LoadPackage() {}

    public static final class LoadPackageParam {
        public String packageName;
        public String processName;
        public ClassLoader classLoader;
        public ApplicationInfo appInfo;
        public boolean isFirstApplication;
    }
}
