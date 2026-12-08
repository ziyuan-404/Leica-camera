package com.kobbin.leicaflavor;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Paths;

public final class StyleResourceTestLauncher {
    public static void main(String[] args) throws Exception {
        String module = Paths.get(args[0], "module.apk").toRealPath().toString();
        URL classes = StyleResourceTestLauncher.class.getProtectionDomain().getCodeSource().getLocation();
        try (URLClassLoader loader = new URLClassLoader(new URL[] {classes}, ClassLoader.getPlatformClassLoader()) {
            @Override public String toString() { return "TestDexLoader[" + module + "]"; }
        }) {
            Class<?> target = loader.loadClass("com.kobbin.leicaflavor.StyleResourceRecoveryTest");
            target.getMethod("main", String[].class).invoke(null, (Object)args);
        }
    }
}
