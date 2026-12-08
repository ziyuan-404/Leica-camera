package de.robv.android.xposed;
public final class XposedHelpers {
    public static XC_MethodHook callback;
    public static XC_MethodHook.Unhook findAndHookMethod(String klass, ClassLoader loader, String method, Object... args) {
        if (!klass.equals("com.android.camera.data.data.i") || !method.equals("U") || args.length!=3
                || args[0]!=int.class || args[1]!=boolean.class) throw new AssertionError("hook signature");
        callback=(XC_MethodHook)args[2]; return null;
    }
    public static Class<?> findClass(String name, ClassLoader loader) {
        try { return Class.forName(name); } catch (Exception e) { throw new RuntimeException(e); }
    }
    public static Object callStaticMethod(Class<?> clazz,String name,Object... args) {
        try { return clazz.getMethod(name).invoke(null); } catch (Exception e) { throw new RuntimeException(e); }
    }
    public static Object callMethod(Object object,String name,Object... args) {
        try { return object.getClass().getMethod(name).invoke(object); } catch (Exception e) { throw new RuntimeException(e); }
    }
}
