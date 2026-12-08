package com.kobbin.leicaflavor.compat;

import java.lang.reflect.Array;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Reflection helpers limited to methods used by the camera/editor business sources. */
public final class XposedHelpers {
    private static final Map<Class<?>, Class<?>> BOXED = new HashMap<>();
    private static final Map<Class<?>, Class<?>> UNBOXED = new HashMap<>();
    private static final int LOOKUP_CACHE_CAPACITY = 256;
    private static final int LOOKUP_METHODS = 1;
    private static final int LOOKUP_FIELD = 2;
    private static final Comparator<Method> METHOD_ORDER = new Comparator<Method>() {
        @Override
        public int compare(Method left, Method right) {
            int order = Boolean.compare(left.isBridge(), right.isBridge());
            if (order != 0) return order;
            order = Boolean.compare(left.isSynthetic(), right.isSynthetic());
            if (order != 0) return order;
            order = compareTypes(left.getParameterTypes(), right.getParameterTypes());
            if (order != 0) return order;
            order = left.getReturnType().getName().compareTo(right.getReturnType().getName());
            if (order != 0) return order;
            // Preserve a stable tie-break for duplicate JVM signatures without
            // resolving generic strings for every unrelated method in the class.
            return left.toGenericString().compareTo(right.toGenericString());
        }
    };
    // ponytail: one short synchronized LRU capped at 256 process-local keys; stripe it only if contention is measured.
    private static final Map<LookupKey, Object> LOOKUP_CACHE = new LinkedHashMap<LookupKey, Object>(32, 0.75f, true) {
        @Override
        protected boolean removeEldestEntry(Map.Entry<LookupKey, Object> eldest) {
            return size() > LOOKUP_CACHE_CAPACITY;
        }
    };

    static {
        box(boolean.class, Boolean.class); box(byte.class, Byte.class); box(short.class, Short.class);
        box(char.class, Character.class); box(int.class, Integer.class); box(long.class, Long.class);
        box(float.class, Float.class); box(double.class, Double.class); box(void.class, Void.class);
    }

    private XposedHelpers() {}

    private static void box(Class<?> primitive, Class<?> boxed) {
        BOXED.put(primitive, boxed);
        UNBOXED.put(boxed, primitive);
    }

    public static Class<?> findClass(String className, ClassLoader loader) {
        if (className == null) throw new NullPointerException("className");
        try {
            return Class.forName(className, false, loader);
        } catch (ClassNotFoundException error) {
            return XposedHelpers.<RuntimeException, Class<?>>sneakyThrow(error);
        }
    }

    public static XC_MethodHook.Unhook findAndHookMethod(Class<?> type, String name,
                                                          Object... parameterTypesAndCallback) {
        if (type == null) throw new NullPointerException("type");
        HookSpec spec = hookSpec(type.getClassLoader(), parameterTypesAndCallback);
        Method method = findMethodExact(type, name, spec.parameterTypes);
        return XposedBridge.hookMethod(method, spec.callback);
    }

    public static XC_MethodHook.Unhook findAndHookMethod(String className, ClassLoader loader, String name,
                                                          Object... parameterTypesAndCallback) {
        return findAndHookMethod(findClass(className, loader), name, parameterTypesAndCallback);
    }

    public static XC_MethodHook.Unhook findAndHookConstructor(String className, ClassLoader loader,
                                                               Object... parameterTypesAndCallback) {
        return findAndHookConstructor(findClass(className, loader), parameterTypesAndCallback);
    }

    private static XC_MethodHook.Unhook findAndHookConstructor(Class<?> type,
                                                                Object... parameterTypesAndCallback) {
        if (type == null) throw new NullPointerException("type");
        HookSpec spec = hookSpec(type.getClassLoader(), parameterTypesAndCallback);
        Constructor<?> constructor = findConstructorExact(type, spec.parameterTypes);
        return XposedBridge.hookMethod(constructor, spec.callback);
    }

    private static Method findMethodExact(Class<?> type, String name, Class<?>[] parameterTypes) {
        if (name == null) throw new NullPointerException("name");
        for (Method method : methodsNamed(type, name)) {
            if (Arrays.equals(method.getParameterTypes(), parameterTypes)) {
                makeAccessible(method);
                return method;
            }
        }
        throw new IllegalArgumentException("No exact method " + type.getName() + "." + name
                + Arrays.toString(parameterTypes));
    }

    private static Constructor<?> findConstructorExact(Class<?> type, Class<?>[] parameterTypes) {
        for (Constructor<?> constructor : type.getDeclaredConstructors()) {
            if (Arrays.equals(constructor.getParameterTypes(), parameterTypes)) {
                makeAccessible(constructor);
                return constructor;
            }
        }
        throw new IllegalArgumentException("No exact constructor " + type.getName()
                + Arrays.toString(parameterTypes));
    }

    public static Method findMethodBestMatch(Class<?> type, String name, Class<?>... parameterTypes) {
        if (type == null || name == null) throw new NullPointerException();
        Class<?>[] requested = parameterTypes == null ? new Class<?>[0] : parameterTypes.clone();
        List<Method> candidates = methodsNamed(type, name);
        Method best = choose(candidates, requested, "method " + type.getName() + "." + name);
        makeAccessible(best);
        return best;
    }

    public static Object callMethod(Object target, String name, Object... args) {
        if (target == null) throw new NullPointerException("target");
        Object[] actual = args == null ? new Object[0] : args;
        Method method = choose(methodsNamed(target.getClass(), name), argumentTypes(actual),
                "method " + target.getClass().getName() + "." + name);
        makeAccessible(method);
        return invoke(method, target, actual);
    }

    public static Object callStaticMethod(Class<?> type, String name, Object... args) {
        if (type == null || name == null) throw new NullPointerException();
        Object[] actual = args == null ? new Object[0] : args;
        List<Method> staticMethods = new ArrayList<>();
        for (Method method : methodsNamed(type, name))
            if (Modifier.isStatic(method.getModifiers())) staticMethods.add(method);
        Method method = choose(staticMethods, argumentTypes(actual), "static method " + type.getName() + "." + name);
        makeAccessible(method);
        return invoke(method, null, actual);
    }

    public static <T> T newInstance(Class<T> type, Object... args) {
        if (type == null) throw new NullPointerException("type");
        Object[] actual = args == null ? new Object[0] : args;
        Constructor<?> constructor = findConstructorBestMatch(type, argumentTypes(actual));
        makeAccessible(constructor);
        try {
            @SuppressWarnings("unchecked") T result = (T) constructor.newInstance(actual);
            return result;
        } catch (InvocationTargetException error) {
            return XposedHelpers.<RuntimeException, T>sneakyThrow(causeOrSelf(error));
        } catch (ReflectiveOperationException error) {
            return XposedHelpers.<RuntimeException, T>sneakyThrow(error);
        }
    }

    public static int getIntField(Object target, String name) {
        Object value = getFieldValue(findField(target == null ? null : target.getClass(), name), target);
        if (value instanceof Number) return ((Number) value).intValue();
        if (value instanceof Character) return ((Character) value).charValue();
        throw new IllegalArgumentException("Field is not numeric: " + name);
    }

    public static Object getObjectField(Object target, String name) {
        if (target == null) throw new NullPointerException("target");
        return getFieldValue(findField(target.getClass(), name), target);
    }

    public static boolean getBooleanField(Object target, String name) {
        if (target == null) throw new NullPointerException("target");
        Object value = getFieldValue(findField(target.getClass(), name), target);
        if (!(value instanceof Boolean)) throw new IllegalArgumentException("Field is not boolean: " + name);
        return (Boolean) value;
    }

    public static void setBooleanField(Object target, String name, boolean value) {
        if (target == null) throw new NullPointerException("target");
        setFieldValue(findField(target.getClass(), name), target, value);
    }

    public static void setStaticBooleanField(Class<?> type, String name, boolean value) {
        Field field = findField(type, name);
        if (!Modifier.isStatic(field.getModifiers()))
            throw new IllegalArgumentException("Field is not static: " + field);
        setFieldValue(field, null, value);
    }

    public static boolean getStaticBooleanField(Class<?> type, String name) {
        Object value = getStaticFieldValue(type, name);
        if (!(value instanceof Boolean)) throw new IllegalArgumentException("Field is not boolean: " + name);
        return (Boolean) value;
    }

    public static int getStaticIntField(Class<?> type, String name) {
        Object value = getStaticFieldValue(type, name);
        if (value instanceof Number) return ((Number) value).intValue();
        if (value instanceof Character) return ((Character) value).charValue();
        throw new IllegalArgumentException("Field is not numeric: " + name);
    }

    public static Object getStaticObjectField(Class<?> type, String name) {
        return getStaticFieldValue(type, name);
    }

    public static void setObjectField(Object target, String name, Object value) {
        if (target == null) throw new NullPointerException("target");
        setFieldValue(findField(target.getClass(), name), target, value);
    }

    public static void setStaticObjectField(Class<?> type, String name, Object value) {
        Field field = findField(type, name);
        if (!Modifier.isStatic(field.getModifiers()))
            throw new IllegalArgumentException("Field is not static: " + field);
        setFieldValue(field, null, value);
    }

    private static Object getStaticFieldValue(Class<?> type, String name) {
        if (type == null) throw new NullPointerException("type");
        Field field = findField(type, name);
        if (!Modifier.isStatic(field.getModifiers())) throw new IllegalArgumentException("Field is not static: " + field);
        return getFieldValue(field, null);
    }

    private static Object getFieldValue(Field field, Object target) {
        makeAccessible(field);
        try {
            return field.get(target);
        } catch (IllegalAccessException error) {
            return XposedHelpers.<RuntimeException, Object>sneakyThrow(error);
        }
    }

    private static void setFieldValue(Field field, Object target, Object value) {
        makeAccessible(field);
        try {
            field.set(target, value);
        } catch (IllegalAccessException error) {
            XposedHelpers.<RuntimeException, Object>sneakyThrow(error);
        }
    }

    private static Field findField(Class<?> type, String name) {
        if (type == null || name == null) throw new NullPointerException();
        Field cached = (Field) cachedLookup(type, name, LOOKUP_FIELD);
        if (cached != null) {
            makeAccessible(cached);
            return cached;
        }
        for (Class<?> current = type; current != null; current = current.getSuperclass()) {
            try {
                Field field = current.getDeclaredField(name);
                Field selected = (Field) cacheLookup(type, name, LOOKUP_FIELD, field);
                makeAccessible(selected);
                return selected;
            } catch (NoSuchFieldException ignored) {
                // Continue through superclasses to include inherited private fields.
            }
        }
        throw new IllegalArgumentException("Field " + name + " not found in " + type.getName());
    }

    private static Constructor<?> findConstructorBestMatch(Class<?> type, Class<?>[] argumentTypes) {
        List<Constructor<?>> candidates = Arrays.asList(type.getDeclaredConstructors());
        Constructor<?> result = choose(candidates, argumentTypes, "constructor " + type.getName());
        makeAccessible(result);
        return result;
    }

    @SuppressWarnings("unchecked")
    private static List<Method> methodsNamed(Class<?> type, String name) {
        if (name == null) return scanMethodsNamed(type, name);
        List<Method> cached = (List<Method>) cachedLookup(type, name, LOOKUP_METHODS);
        if (cached != null) return cached;
        List<Method> methods = scanMethodsNamed(type, name);
        if (methods.isEmpty()) return methods;
        List<Method> immutable = Collections.unmodifiableList(new ArrayList<>(methods));
        return (List<Method>) cacheLookup(type, name, LOOKUP_METHODS, immutable);
    }

    private static List<Method> scanMethodsNamed(Class<?> type, String name) {
        List<Method> methods = new ArrayList<>();
        Set<String> signatures = new HashSet<>();
        for (Class<?> current = type; current != null; current = current.getSuperclass()) {
            addDeclaredMethodsNamed(current.getDeclaredMethods(), name, methods, signatures);
            addInterfaceMethods(current.getInterfaces(), name, methods, signatures);
        }
        return methods;
    }

    private static Object cachedLookup(Class<?> type, String name, int kind) {
        synchronized (LOOKUP_CACHE) {
            return LOOKUP_CACHE.get(new LookupKey(type, name, kind));
        }
    }

    private static Object cacheLookup(Class<?> type, String name, int kind, Object value) {
        LookupKey key = new LookupKey(type, name, kind);
        synchronized (LOOKUP_CACHE) {
            Object cached = LOOKUP_CACHE.get(key);
            if (cached != null) return cached;
            LOOKUP_CACHE.put(key, value);
            return value;
        }
    }

    private static void addInterfaceMethods(Class<?>[] interfaces, String name, List<Method> methods,
                                            Set<String> signatures) {
        for (Class<?> iface : interfaces) {
            addDeclaredMethodsNamed(iface.getDeclaredMethods(), name, methods, signatures);
            addInterfaceMethods(iface.getInterfaces(), name, methods, signatures);
        }
    }

    private static void addDeclaredMethodsNamed(Method[] declared, String name, List<Method> methods,
                                                Set<String> signatures) {
        int matching = 0;
        for (Method method : declared) {
            if (name.equals(method.getName())) declared[matching++] = method;
        }
        Arrays.sort(declared, 0, matching, METHOD_ORDER);
        for (int i = 0; i < matching; i++) {
            Method method = declared[i];
            if (signatures.add(signature(method))) methods.add(method);
        }
    }

    private static int compareTypes(Class<?>[] left, Class<?>[] right) {
        int count = Math.min(left.length, right.length);
        for (int i = 0; i < count; i++) {
            int order = left[i].getName().compareTo(right[i].getName());
            if (order != 0) return order;
        }
        return Integer.compare(left.length, right.length);
    }

    private static String signature(Method method) {
        return method.getName() + Arrays.toString(method.getParameterTypes());
    }

    private static Class<?>[] argumentTypes(Object[] args) {
        Class<?>[] types = new Class<?>[args.length];
        for (int i = 0; i < args.length; i++) types[i] = args[i] == null ? null : args[i].getClass();
        return types;
    }

    private static <T extends java.lang.reflect.Executable> T choose(List<T> candidates, Class<?>[] requested,
                                                                      String description) {
        List<Candidate<T>> viable = new ArrayList<>();
        for (T executable : candidates) {
            Class<?>[] formal = executable.getParameterTypes();
            if (formal.length != requested.length) continue;
            int score = 0;
            boolean compatible = true;
            for (int i = 0; i < formal.length; i++) {
                int item = conversionCost(requested[i], formal[i]);
                if (item < 0) { compatible = false; break; }
                score += item;
            }
            if (compatible) viable.add(new Candidate<>(executable, score));
        }
        if (viable.isEmpty())
            throw new IllegalArgumentException("No compatible " + description + " for " + Arrays.toString(requested));
        int min = Integer.MAX_VALUE;
        for (Candidate<T> candidate : viable) min = Math.min(min, candidate.score);
        final int bestScore = min;
        viable.removeIf(candidate -> candidate.score != bestScore);
        List<Candidate<T>> mostSpecific = new ArrayList<>();
        for (Candidate<T> candidate : viable) {
            boolean beaten = false;
            for (Candidate<T> other : viable) {
                if (candidate != other && moreSpecific(other.executable, candidate.executable)) {
                    beaten = true;
                    break;
                }
            }
            if (!beaten) mostSpecific.add(candidate);
        }
        if (mostSpecific.size() != 1) {
            List<String> names = new ArrayList<>();
            for (Candidate<T> candidate : mostSpecific) names.add(candidate.executable.toString());
            throw new IllegalArgumentException("Ambiguous " + description + ": " + names);
        }
        return mostSpecific.get(0).executable;
    }

    private static int conversionCost(Class<?> source, Class<?> target) {
        if (source == null) return target.isPrimitive() ? -1 : 64;
        if (source == target) return 0;
        if (target.isPrimitive()) {
            Class<?> primitive = source.isPrimitive() ? source : UNBOXED.get(source);
            if (primitive == null) return -1;
            if (primitive == target) return source.isPrimitive() ? 0 : 1;
            int distance = primitiveWidenDistance(primitive, target);
            return distance < 0 ? -1 : 2 + distance;
        }
        Class<?> referenceSource = source.isPrimitive() ? BOXED.get(source) : source;
        if (referenceSource == null || !target.isAssignableFrom(referenceSource)) return -1;
        int distance = referenceDistance(referenceSource, target);
        return (source.isPrimitive() ? 4 : 1) + distance;
    }

    private static int primitiveWidenDistance(Class<?> source, Class<?> target) {
        if (source == boolean.class || target == boolean.class || source == void.class || target == void.class) return -1;
        Class<?>[] order;
        if (source == byte.class) order = new Class<?>[]{short.class, int.class, long.class, float.class, double.class};
        else if (source == short.class) order = new Class<?>[]{int.class, long.class, float.class, double.class};
        else if (source == char.class) order = new Class<?>[]{int.class, long.class, float.class, double.class};
        else if (source == int.class) order = new Class<?>[]{long.class, float.class, double.class};
        else if (source == long.class) order = new Class<?>[]{float.class, double.class};
        else if (source == float.class) order = new Class<?>[]{double.class};
        else return -1;
        for (int i = 0; i < order.length; i++) if (order[i] == target) return i + 1;
        return -1;
    }

    private static int referenceDistance(Class<?> source, Class<?> target) {
        if (source == target) return 0;
        ArrayDeque<Class<?>> queue = new ArrayDeque<>();
        Map<Class<?>, Integer> distances = new HashMap<>();
        queue.add(source);
        distances.put(source, 0);
        while (!queue.isEmpty()) {
            Class<?> current = queue.remove();
            int distance = distances.get(current) + 1;
            Class<?> parent = current.getSuperclass();
            if (parent != null && !distances.containsKey(parent)) {
                if (parent == target) return distance;
                distances.put(parent, distance);
                queue.add(parent);
            }
            for (Class<?> iface : current.getInterfaces()) {
                if (!distances.containsKey(iface)) {
                    if (iface == target) return distance;
                    distances.put(iface, distance);
                    queue.add(iface);
                }
            }
        }
        return 100;
    }

    private static boolean moreSpecific(java.lang.reflect.Executable first,
                                        java.lang.reflect.Executable second) {
        Class<?>[] a = first.getParameterTypes();
        Class<?>[] b = second.getParameterTypes();
        boolean strictly = false;
        for (int i = 0; i < a.length; i++) {
            if (a[i] == b[i]) continue;
            if (b[i].isPrimitive() && a[i].isPrimitive()) {
                if (primitiveWidenDistance(a[i], b[i]) < 0) return false;
            } else if (!b[i].isPrimitive() && !a[i].isPrimitive() && b[i].isAssignableFrom(a[i])) {
                // valid narrowing to a more specific reference
            } else return false;
            strictly = true;
        }
        if (strictly) return true;
        Class<?> firstOwner = first.getDeclaringClass();
        Class<?> secondOwner = second.getDeclaringClass();
        return firstOwner != secondOwner && secondOwner.isAssignableFrom(firstOwner);
    }

    private static HookSpec hookSpec(ClassLoader parameterLoader, Object[] values) {
        if (values == null || values.length == 0 || !(values[values.length - 1] instanceof XC_MethodHook))
            throw new IllegalArgumentException("Last argument must be an XC_MethodHook callback");
        Class<?>[] types = new Class<?>[values.length - 1];
        for (int i = 0; i < types.length; i++) {
            Object parameter = values[i];
            if (parameter instanceof Class<?>) types[i] = (Class<?>) parameter;
            else if (parameter instanceof String) types[i] = resolveParameterType((String) parameter, parameterLoader);
            else throw new IllegalArgumentException("Hook parameter " + i + " must be a Class or class name");
        }
        return new HookSpec(types, (XC_MethodHook) values[values.length - 1]);
    }

    private static Class<?> resolveParameterType(String name, ClassLoader loader) {
        if (name.isEmpty()) throw new IllegalArgumentException("Hook parameter class name is empty");
        if (name.endsWith("[]")) {
            Class<?> component = resolveParameterType(name.substring(0, name.length() - 2), loader);
            return Array.newInstance(component, 0).getClass();
        }
        switch (name) {
            case "boolean": return boolean.class;
            case "byte": return byte.class;
            case "short": return short.class;
            case "char": return char.class;
            case "int": return int.class;
            case "long": return long.class;
            case "float": return float.class;
            case "double": return double.class;
            case "void": return void.class;
            default: return findClass(name, loader);
        }
    }

    private static Object invoke(Method method, Object receiver, Object[] args) {
        try {
            return method.invoke(receiver, args);
        } catch (InvocationTargetException error) {
            return XposedHelpers.<RuntimeException, Object>sneakyThrow(causeOrSelf(error));
        } catch (ReflectiveOperationException error) {
            return XposedHelpers.<RuntimeException, Object>sneakyThrow(error);
        }
    }

    private static Throwable causeOrSelf(InvocationTargetException error) {
        return error.getCause() == null ? error : error.getCause();
    }

    private static void makeAccessible(java.lang.reflect.AccessibleObject object) {
        try {
            object.setAccessible(true);
        } catch (RuntimeException error) {
            throw error;
        }
    }

    @SuppressWarnings("unchecked")
    private static <E extends Throwable, T> T sneakyThrow(Throwable error) throws E {
        throw (E) error;
    }

    private static final class HookSpec {
        final Class<?>[] parameterTypes;
        final XC_MethodHook callback;
        HookSpec(Class<?>[] parameterTypes, XC_MethodHook callback) {
            this.parameterTypes = parameterTypes;
            this.callback = callback;
        }
    }

    private static final class LookupKey {
        final Class<?> type;
        final String name;
        final int kind;

        LookupKey(Class<?> type, String name, int kind) {
            this.type = type;
            this.name = name;
            this.kind = kind;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof LookupKey)) return false;
            LookupKey key = (LookupKey) other;
            return type == key.type && kind == key.kind && name.equals(key.name);
        }

        @Override
        public int hashCode() {
            int result = System.identityHashCode(type);
            result = 31 * result + name.hashCode();
            return 31 * result + kind;
        }
    }

    private static final class Candidate<T extends java.lang.reflect.Executable> {
        final T executable;
        final int score;
        Candidate(T executable, int score) {
            this.executable = executable;
            this.score = score;
        }
    }
}
