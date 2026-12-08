package com.kobbin.leicaflavor;

/** Avoid spawning two getprop processes on every readiness poll. */
public final class StartupProperties {
    private static volatile java.lang.reflect.Method getter;
    public static String read(String name) throws Exception {
        try {
            java.lang.reflect.Method method = getter;
            if (method == null) {
                method = Class.forName("android.os.SystemProperties").getMethod("get", String.class);
                getter = method;
            }
            return (String)method.invoke(null, name);
        } catch (ReflectiveOperationException | SecurityException unavailable) {
            Process process = new ProcessBuilder("/system/bin/getprop", name).start();
            try (java.io.BufferedReader in = new java.io.BufferedReader(
                    new java.io.InputStreamReader(process.getInputStream()))) {
                String value = in.readLine();
                if (process.waitFor() != 0) throw new java.io.IOException("getprop");
                return value == null ? "" : value.trim();
            }
        }
    }
}
