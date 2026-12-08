package com.kobbin.leicaflavor;

/** Class and defining-loader contract for the exact mode-256 implementation. */
public final class ExactModuleContract {
    private ExactModuleContract() {}

    public static boolean validClass(Class<?> exactClass, Class<?> methodParameterClass,
            ClassLoader cameraLoader, String expectedName) {
        return exactClass != null && methodParameterClass != null && cameraLoader != null
                && expectedName != null && expectedName.equals(exactClass.getName())
                && exactClass.getClassLoader() == cameraLoader
                && methodParameterClass.getClassLoader() == cameraLoader
                && methodParameterClass.isAssignableFrom(exactClass);
    }

    public static boolean matches(Object instance, Class<?> exactClass,
            Class<?> methodParameterClass, ClassLoader cameraLoader, String expectedName) {
        return instance != null
                && validClass(exactClass, methodParameterClass, cameraLoader, expectedName)
                && instance.getClass() == exactClass;
    }
}
